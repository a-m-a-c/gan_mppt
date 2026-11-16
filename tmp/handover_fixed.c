#include "mode_single_channel_mppt_cv.h"
#include "channel.h"
#include "system.h"
#include "control.h"
#include "pi.h"
#include "perturb_observe.h"
#include "mppt_v1.h"
#include "measure_io.h"
#include "pwm.h"
#include "main.h"
#include "command.h"
#include <math.h>

#define MPPT_CV_DUTY_MAX 700U
#define MPPT_CV_HYSTERESIS_MV 1000U // Return to MPPT at target - 1 V.
#define MPPT_CV_ENTRY_MARGIN_MV 50U // Enter 50 mV early to allow CV loop takeover.
#define PO_PERIOD_MS 20U // 50 Hz maximum: 10 ms blanking + 10 ms averaging.
#define PO_AVERAGE_MS 10U
#define PO_ARRIVED_MV 75.0f // Same settling criteria as the MPPT measurement mode.
#define PO_STABLE_MV 100.0f
#define MPPT_CV_PERIOD_MS 1U // At most 1000 Hz control, using fresh INA feedback.
#define MPPT_CV_DIAGNOSTIC_MS 40U // 25 Hz diagnostics preserve raw UART capacity.
#define MPPT_CV_CURRENT_BACKOFF_A 8.5f // Existing duty backoff at 8 A source limit +0.5 A.
#define MPPT_CV_TIMEOUT_MS 3600000U // Long transition test watchdog: 60*60*1000 ms.

static control_config_t config = {
  .ramp_limit_enabled = true, .channel_a_enabled = true, .ramp_rate_per_ms = 1,
};
static pi_t pi, input_pi;
static po_t po;
static bool cv_phase, phase_changed;
static uint32_t last_po_ms, window_start, window_count;
static float power_sum, window_min, window_max;

static float input_minimum(uint16_t output_mv) {
  // Reachability at 70% duty, plus the existing 0.5 V startup headroom.
  return fmaxf(2000.0f, output_mv * 0.30f + 500.0f);
}

static void reset_search(uint32_t now) {
  po_reset(&po, po.target);
  last_po_ms = now;
  window_count = 0U;
}

static bool input_limited, current_backoff;
static float feedforward_duty;
static float cv_feedback_mv;
static float feedforward_vin[5]; // Five fresh 1 ms control samples: nominal 2 ms group delay.
static uint8_t feedforward_index, feedforward_count;
static bool owned, released, running, target_pending;
static uint16_t target_mv, pending_mv, requested_duty;
static uint32_t entered_ms, stable_ms, last_control_ms, last_sample_ms;
static uint32_t last_diagnostic_ms;
static float min_v, max_v;
static mppt_status_t status;

static float input_feedforward(float vin_v) {
  feedforward_vin[feedforward_index] = vin_v;
  feedforward_index = (feedforward_index + 1U) % 5U;
  if (feedforward_count < 5U) feedforward_count++;
  float sum = 0.0f;
  for (uint8_t i = 0U; i < feedforward_count; i++) sum += feedforward_vin[i];
  vin_v = sum / feedforward_count;
  // Ideal CCM boost: D = 1 - Vin/Vtarget; 1000 duty units = 100%.
  // PI corrects losses/model error; this estimate does not assume available PV power.
  const float duty = PWM_DUTY_SCALE * (1.0f - vin_v * 1000.0f / target_mv);
  return fminf(MPPT_CV_DUTY_MAX, fmaxf(0.0f, duty));
}

static bool target_ok(uint16_t mv) {
  // Reference leaves 400 mV below the 12*4.2 V hard ceiling.
  return mv >= 5000U && mv <= 50000U;
}

bool mode_single_channel_mppt_cv_set_target(uint16_t mv) {
  if (!owned || !target_ok(mv)) return false;
  pending_mv = mv;
  target_pending = true;
  return true;
}

mode_request_result_t mode_single_channel_mppt_cv_begin(void) {
  pwm_stop_all();
  if (sys.vbus_mv >= 50400U) return MODE_INIT_FAULT;
  if (!measure_io_begin(CHANNEL_A)) return MODE_INIT_REFUSED;
  owned = true;
  released = running = target_pending = false;
  target_mv = 48000U;
  pending_mv = requested_duty = 0U;
  cv_phase = phase_changed = false;
  po_init(&po, 100.0f, input_minimum(target_mv), 30500.0f, 25000.0f);
  reset_search(HAL_GetTick());
  feedforward_duty = 0.0f;
  input_limited = current_backoff = false;
  status = (mppt_status_t){0};
  entered_ms = stable_ms = last_control_ms = HAL_GetTick();
  last_diagnostic_ms = entered_ms;
  min_v = INFINITY;
  max_v = -INFINITY;
  measure_io_set_flags(MEASURE_MPPT_CV | MEASURE_START_GATED);
  control_init(&config);
  pi_init(&pi, 0.002f, 0.30f, 0.0f, MPPT_CV_DUTY_MAX);
  pi_init(&input_pi, 0.004f, 0.60f, 0.0f, MPPT_CV_DUTY_MAX);
  return MODE_INIT_OK;
}

void mode_single_channel_mppt_cv_end(void) {
  if (!owned) return;
  pwm_stop_all();
  measure_io_end();
  owned = released = running = target_pending = false;
}

static mode_state_t stop_on_fault(void) {
  mode_single_channel_mppt_cv_end();
  return MODE_STATE_FAULTED;
}

mode_state_t mode_single_channel_mppt_cv_service(bool stopping) {
  if (stopping) {
    mode_single_channel_mppt_cv_end();
    return MODE_STATE_EXIT;
  }
  const uint32_t now = HAL_GetTick();
  channel_t *ch = channel_by_id(CHANNEL_A);
  if (pwm_faults_present() || measure_io_failed() ||
      sys.vbus_mv >= 50400U || now - entered_ms >= MPPT_CV_TIMEOUT_MS) return stop_on_fault();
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
    po.target_min = input_minimum(target_mv);
    reset_search(now);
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
    measure_io_set_flags(MEASURE_MPPT_CV | MEASURE_START_GATED | MEASURE_START_ACCEPTED);
  }
  if (released && !running) {
    min_v = fminf(min_v, ch->telem.vin_v);
    max_v = fmaxf(max_v, ch->telem.vin_v);
    // Boost reference must exceed Vin and be reachable at D <= 0.70.
    if (ch->telem.vin_v * 1000.0f + 500.0f > target_mv ||
        ch->telem.vin_v * 1000.0f < target_mv * 0.30f + 500.0f || max_v - min_v > 0.2f) {
      stable_ms = now;
      min_v = max_v = ch->telem.vin_v;
    } else if (now - stable_ms >= 2000U) {
      // Begin at zero duty; subsequent requests pass through the existing ramp.
      if (!pwm_start(CHANNEL_A, 0U)) return stop_on_fault();
      pi_reset(&pi);
      cv_feedback_mv = ch->telem.vout_v * 1000.0f;
      feedforward_index = feedforward_count = 0U;
      feedforward_duty = input_feedforward(ch->telem.vin_v);
      // Cancel the initial estimate so startup still begins at zero total duty.
      pi_track(&pi, -feedforward_duty);
      pi_reset(&input_pi);
      po_reset(&po, ch->telem.vin_v * 1000.0f); // Start at measured Vin, within search bounds.
      reset_search(now);
      input_pi.last_error = ch->telem.vin_v * 1000.0f - po.target;
      pi_track(&input_pi, 0.0f);
      requested_duty = 0U;
      last_sample_ms = ch->telem.tick_ms;
      running = true;
    }
  }
  if (running && (ch->pwm.op_state != PWM_STATE_RUNNING || ch->telem.vin_v < 4.0f)) return stop_on_fault();
  if (now - last_control_ms >= MPPT_CV_PERIOD_MS) {
    last_control_ms = now;
    if (running && ch->telem.tick_ms != last_sample_ms) {
      uint32_t dt = ch->telem.tick_ms - last_sample_ms;
      last_sample_ms = ch->telem.tick_ms;
      if (dt > 3U) {
        cv_feedback_mv = ch->telem.vout_v * 1000.0f;
        feedforward_index = feedforward_count = 0U;
        window_count = 0U;
      } // No averaging across missing observations.
      if (dt > 120U) dt = 120U;
      const bool next_cv = cv_phase ? ch->telem.vout_v * 1000.0f > target_mv - MPPT_CV_HYSTERESIS_MV
                                    : ch->telem.vout_v * 1000.0f >= target_mv - MPPT_CV_ENTRY_MARGIN_MV;
      phase_changed = next_cv != cv_phase;
      if (phase_changed) {
        cv_phase = next_cv;
        if (cv_phase) {
          cv_feedback_mv = ch->telem.vout_v * 1000.0f;
          pi.last_error = target_mv - cv_feedback_mv;
          pi_track(&pi, ch->pwm.duty_applied - feedforward_duty);
        } else {
          po_reset(&po, ch->telem.vin_v * 1000.0f);
          input_pi.last_error = ch->telem.vin_v * 1000.0f - po.target;
          pi_track(&input_pi, ch->pwm.duty_applied);
        }
        reset_search(now); // Never compare curtailed power with the old MPP sample.
        measure_io_set_flags(MEASURE_MPPT_CV | MEASURE_START_GATED | MEASURE_START_ACCEPTED |
                             (cv_phase ? MEASURE_CV_PHASE : 0U));
      }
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
      pi.out_max = MPPT_CV_DUTY_MAX - feedforward_duty;
      const float raw_output_mv = ch->telem.vout_v * 1000.0f;
      // 5 ms time constant: alpha = dt / (5 ms + dt).
      cv_feedback_mv += (raw_output_mv - cv_feedback_mv) * dt / (5.0f + dt);
      const float feedback_mv = raw_output_mv >= target_mv ? fmaxf(raw_output_mv, cv_feedback_mv) : cv_feedback_mv;
      const float correction = pi_update(&pi, target_mv, feedback_mv, dt);
      // Moving feed-forward bounds must not strand the integral outside the range.
      if (pi.clamped) pi_track(&pi, correction);
      const float total = feedforward_duty + correction;
      // Increasing boost duty loads the source: reverse the input PI error.
      const float input_request = pi_update(&input_pi, ch->telem.vin_v * 1000.0f,
                                            po.target, dt);
      if (input_pi.clamped) pi_track(&input_pi, input_request);
      // MPPT owns duty until CV entry; output PI tracks without curtailing search.
      input_limited = !cv_phase || input_request < total;
      const float selected = input_limited ? input_request : total;
      requested_duty = (uint16_t)fminf(MPPT_CV_DUTY_MAX, fmaxf(0.0f, selected));
      // Track only the inactive controller; preserve the winner's fractional integral.
      if (input_limited) pi_track(&pi, requested_duty - feedforward_duty);
      else pi_track(&input_pi, requested_duty);
      current_backoff = ch->telem.iin_a >= MPPT_CV_CURRENT_BACKOFF_A;
      if (current_backoff) {
        // Back off 2 units per fresh ms (0.2% duty); input OCP is hardware-enforced.
        const uint16_t backoff = ch->pwm.duty_applied > 2U ? ch->pwm.duty_applied - 2U : 0U;
        if (backoff < requested_duty) requested_duty = backoff;
        pi_track(&pi, requested_duty - feedforward_duty);
        pi_track(&input_pi, requested_duty);
      }
      control_set_duty(CHANNEL_A, requested_duty);
      // P&O observes only settled, uncurtailed input regulation.
      const float vin_mv = ch->telem.vin_v * 1000.0f;
      if (cv_phase || !input_limited || current_backoff ||
          ch->pwm.duty_applied != requested_duty ||
          fabsf(vin_mv - po.target) > PO_ARRIVED_MV || now - last_po_ms < PO_AVERAGE_MS) {
        window_count = 0U;
      } else {
        if (window_count && fmaxf(window_max, vin_mv) - fminf(window_min, vin_mv) > PO_STABLE_MV)
          window_count = 0U;
        if (!window_count) {
          window_start = now;
          window_min = window_max = vin_mv;
          power_sum = 0.0f;
        }
        window_min = fminf(window_min, vin_mv);
        window_max = fmaxf(window_max, vin_mv);
        power_sum += ch->telem.vin_v * ch->telem.iin_a;
        window_count++;
        if (now - last_po_ms >= PO_PERIOD_MS && now - window_start >= PO_AVERAGE_MS &&
            window_count >= (PO_AVERAGE_MS * 2U + 2U) / 3U) {
          (void)po_update(&po, power_sum / window_count);
          status.decisions++;
          status.flags |= MPPT_SETTLED;
          last_po_ms = now;
          window_count = 0U;
        }
      }
    }
  }
  status.target_mv = target_mv;
  status.error_mv = (int32_t)(target_mv - ch->telem.vout_v * 1000.0f);
  status.power_w = ch->telem.vin_v * ch->telem.iin_a;
  status.compared_target_mv = (uint32_t)po.target; // Combined mode: input reference, not output reference.
  status.age_ms = now - last_po_ms;
  status.window_samples = window_count;
  if (po.direction > 0) status.flags |= MPPT_DIRECTION_UP;
  if (cv_phase) status.flags |= MPPT_CV_PHASE;
  if (phase_changed) status.flags |= MPPT_CV_TRANSITION;
  if (input_limited) status.flags |= MPPT_CV_INPUT_LIMITING;
  if (current_backoff) status.flags |= MPPT_CV_CURRENT_BACKOFF;
  // MPD1 carries output target/error, input reference and accepted P&O decision count.
  if ((status.flags & (MPPT_UPDATED | MPPT_CV_TRANSITION | MPPT_SETTLED)) || now - last_diagnostic_ms >= MPPT_CV_DIAGNOSTIC_MS) {
    measure_io_log_mppt(&status);
    last_diagnostic_ms = now;
    phase_changed = false;
  }
  if (running) control_service(CHANNEL_A);
  return MODE_STATE_RUNNING;
}
