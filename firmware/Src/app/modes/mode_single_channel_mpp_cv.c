#include "mode_single_channel_mpp_cv.h"
#include "channel.h"
#include "system.h"
#include "control.h"
#include "pi.h"
#include "mppt_v1.h"
#include "measure_io.h"
#include "pwm.h"
#include "main.h"
#include "command.h"
#include <math.h>

#define MPP_CV_DUTY_MAX 700U
#define MPP_CV_VIN_FLOOR_MV 25000U // Test reference: 25 V, below nominal 26.25 V MPP.
#define MPP_CV_PERIOD_MS 1U // At most 1000 Hz control, using fresh INA feedback.
#define MPP_CV_DIAGNOSTIC_MS 40U // 25 Hz diagnostics preserve raw UART capacity.
#define MPP_CV_CURRENT_BACKOFF_A 8.5f // Existing duty backoff at 8 A source limit +0.5 A.
#define MPP_CV_TIMEOUT_MS 600000U // Independent ten-minute test timeout: 10*60*1000 ms.

static control_config_t config = {
  .ramp_limit_enabled = true, .channel_a_enabled = true, .ramp_rate_per_ms = 1,
};
static pi_t pi, input_pi;
static bool input_limited, current_backoff;
static float feedforward_duty;
static bool owned, released, running, target_pending;
static uint16_t target_mv, pending_mv, requested_duty;
static uint32_t entered_ms, stable_ms, last_control_ms, last_sample_ms;
static uint32_t last_diagnostic_ms;
static float min_v, max_v;
static mppt_status_t status;

static float input_feedforward(float vin_v) {
  // Ideal CCM boost: D = 1 - Vin/Vtarget; 1000 duty units = 100%.
  // PI corrects losses/model error; this estimate does not assume available PV power.
  const float duty = PWM_DUTY_SCALE * (1.0f - vin_v * 1000.0f / target_mv);
  return fminf(MPP_CV_DUTY_MAX, fmaxf(0.0f, duty));
}

static bool target_ok(uint16_t mv) {
  // Reference leaves 400 mV below the 12*4.2 V hard ceiling.
  return mv >= 5000U && mv <= 50000U;
}

bool mode_single_channel_mpp_cv_set_target(uint16_t mv) {
  if (!owned || !target_ok(mv)) return false;
  pending_mv = mv;
  target_pending = true;
  return true;
}

mode_request_result_t mode_single_channel_mpp_cv_begin(void) {
  pwm_stop_all();
  if (sys.vbus_mv >= 50400U) return MODE_INIT_FAULT;
  if (!measure_io_begin(CHANNEL_A)) return MODE_INIT_REFUSED;
  owned = true;
  released = running = target_pending = false;
  target_mv = pending_mv = requested_duty = 0U;
  feedforward_duty = 0.0f;
  input_limited = current_backoff = false;
  status = (mppt_status_t){0};
  entered_ms = stable_ms = last_control_ms = HAL_GetTick();
  last_diagnostic_ms = entered_ms;
  min_v = INFINITY;
  max_v = -INFINITY;
  measure_io_set_flags(MEASURE_MPP_CV | MEASURE_START_GATED);
  control_init(&config);
  pi_init(&pi, 0.004f, 0.60f, 0.0f, MPP_CV_DUTY_MAX);
  pi_init(&input_pi, 0.004f, 0.60f, 0.0f, MPP_CV_DUTY_MAX);
  return MODE_INIT_OK;
}

void mode_single_channel_mpp_cv_end(void) {
  if (!owned) return;
  pwm_stop_all();
  measure_io_end();
  owned = released = running = target_pending = false;
}

static mode_state_t stop_on_fault(void) {
  mode_single_channel_mpp_cv_end();
  return MODE_STATE_FAULTED;
}

mode_state_t mode_single_channel_mpp_cv_service(bool stopping) {
  if (stopping) {
    mode_single_channel_mpp_cv_end();
    return MODE_STATE_EXIT;
  }
  const uint32_t now = HAL_GetTick();
  channel_t *ch = channel_by_id(CHANNEL_A);
  if (pwm_faults_present() || measure_io_failed() ||
      sys.vbus_mv >= 50400U || now - entered_ms >= MPP_CV_TIMEOUT_MS) return stop_on_fault();
  if (!measure_io_ready()) {
    if (now - entered_ms > 1000U) return stop_on_fault();
    return MODE_STATE_RUNNING;
  }
  if (!ch->telem.valid || !isfinite(ch->telem.vin_v) || !isfinite(ch->telem.iin_a) ||
      !isfinite(ch->telem.vout_v) || !isfinite(ch->telem.iout_a) ||
      now - ch->telem.tick_ms > 10U || ch->telem.vin_v >= 35.0f || ch->telem.vin_v < 0.0f ||
      ch->telem.vout_v >= 50.4f || ch->telem.vout_v < 0.0f ||
      ch->telem.iout_a > 8.0f || ch->telem.iin_a < -10.0f || ch->telem.iout_a < -10.0f)
    return stop_on_fault();
  const bool target_changed = target_pending;
  status.flags = MPPT_POWER_VALID;
  if (target_changed) {
    target_mv = pending_mv;
    target_pending = false;
    status.decisions++;
    status.flags |= MPPT_UPDATED;
    if (!running) {
      stable_ms = now;
      min_v = max_v = ch->telem.vin_v;
    }
  }
  if (system_command_received(SYSTEM_COMMAND_START_MEASURE) && target_mv && !released) {
    released = true;
    stable_ms = now;
    min_v = INFINITY;
    max_v = -INFINITY;
    measure_io_set_flags(MEASURE_MPP_CV | MEASURE_START_GATED | MEASURE_START_ACCEPTED);
  }
  if (released && !running) {
    min_v = fminf(min_v, ch->telem.vin_v);
    max_v = fmaxf(max_v, ch->telem.vin_v);
    // Boost reference must exceed Vin and be reachable at D <= 0.70.
    if (ch->telem.vin_v * 1000.0f < MPP_CV_VIN_FLOOR_MV + 500.0f ||
        ch->telem.vin_v * 1000.0f + 500.0f > target_mv ||
        ch->telem.vin_v * 1000.0f < target_mv * 0.30f + 500.0f || max_v - min_v > 0.2f) {
      stable_ms = now;
      min_v = max_v = ch->telem.vin_v;
    } else if (now - stable_ms >= 2000U) {
      // Begin at zero duty; subsequent requests pass through the existing ramp.
      if (!pwm_start(CHANNEL_A, 0U)) return stop_on_fault();
      pi_reset(&pi);
      feedforward_duty = input_feedforward(ch->telem.vin_v);
      // Cancel the initial estimate so startup still begins at zero total duty.
      pi_track(&pi, -feedforward_duty);
      pi_reset(&input_pi);
      input_pi.last_error = ch->telem.vin_v * 1000.0f - MPP_CV_VIN_FLOOR_MV;
      pi_track(&input_pi, 0.0f);
      requested_duty = 0U;
      last_sample_ms = ch->telem.tick_ms;
      running = true;
    }
  }
  if (running && (ch->pwm.op_state != PWM_STATE_RUNNING || ch->telem.vin_v < 4.0f)) return stop_on_fault();
  if (now - last_control_ms >= MPP_CV_PERIOD_MS) {
    last_control_ms = now;
    if (running && ch->telem.tick_ms != last_sample_ms) {
      uint32_t dt = ch->telem.tick_ms - last_sample_ms;
      last_sample_ms = ch->telem.tick_ms;
      if (dt > 120U) dt = 120U;
      if (input_limited || ch->pwm.duty_applied != requested_duty) {
        // Track the previous total command, retaining this sample's input disturbance.
        pi_track(&pi, ch->pwm.duty_applied - feedforward_duty);
        status.flags |= MPPT_PI_TRACKING;
      }
      if (!input_limited || ch->pwm.duty_applied != requested_duty)
        pi_track(&input_pi, ch->pwm.duty_applied);
      feedforward_duty = input_feedforward(ch->telem.vin_v);
      // PI owns the correction; its bounds enforce the limits on total duty.
      pi.out_min = -feedforward_duty;
      pi.out_max = MPP_CV_DUTY_MAX - feedforward_duty;
      const float correction = pi_update(&pi, target_mv, ch->telem.vout_v * 1000.0f, dt);
      // Moving feed-forward bounds must not strand the integral outside the range.
      if (pi.clamped) pi_track(&pi, correction);
      const float total = feedforward_duty + correction;
      // Increasing boost duty loads the source: reverse the input PI error.
      const float input_request = pi_update(&input_pi, ch->telem.vin_v * 1000.0f,
                                            MPP_CV_VIN_FLOOR_MV, dt);
      if (input_pi.clamped) pi_track(&input_pi, input_request);
      input_limited = input_request < total;
      const float selected = fminf(total, input_request);
      requested_duty = (uint16_t)fminf(MPP_CV_DUTY_MAX, fmaxf(0.0f, selected));
      // Track only the inactive controller; preserve the winner's fractional integral.
      if (input_limited) pi_track(&pi, requested_duty - feedforward_duty);
      else pi_track(&input_pi, requested_duty);
      current_backoff = ch->telem.iin_a >= MPP_CV_CURRENT_BACKOFF_A;
      if (current_backoff) {
        // Back off 2 units per fresh ms (0.2% duty); input OCP is hardware-enforced.
        const uint16_t backoff = ch->pwm.duty_applied > 2U ? ch->pwm.duty_applied - 2U : 0U;
        if (backoff < requested_duty) requested_duty = backoff;
        pi_track(&pi, requested_duty - feedforward_duty);
        pi_track(&input_pi, requested_duty);
      }
      control_set_duty(CHANNEL_A, requested_duty);
    }
  }
  status.target_mv = target_mv;
  status.error_mv = (int32_t)(target_mv - ch->telem.vout_v * 1000.0f);
  status.power_w = ch->telem.vin_v * ch->telem.iin_a;
  status.compared_target_mv = target_mv;
  if (input_limited) status.flags |= MPP_CV_INPUT_LIMITING;
  if (current_backoff) status.flags |= MPP_CV_CURRENT_BACKOFF;
  // MPD1 carries output target/error; decisions counts applied references.
  if ((status.flags & MPPT_UPDATED) || now - last_diagnostic_ms >= MPP_CV_DIAGNOSTIC_MS) {
    measure_io_log_mppt(&status);
    last_diagnostic_ms = now;
  }
  if (running) control_service(CHANNEL_A);
  return MODE_STATE_RUNNING;
}
