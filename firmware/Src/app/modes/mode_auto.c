#include "mode_auto.h"
#include "channel.h"
#include "system.h"
#include "control.h"
#include "mppt_v1.h"
#include "pi.h"
#include "pwm.h"
#include "main.h"
#include <math.h>
#define START_DELAY_MS 2000

static control_config_t control_cfg = {
  .ramp_limit_enabled = true,
  .thermal_limit_enabled = false,
  .dynamic_frequency_enabled = false,
  .dynamic_deadtime_enabled = false,
  .dynamic_protection_ceilings_enabled = false,
  .channel_a_enabled = true,
  .channel_b_enabled = true,
  .channel_c_enabled = true,
  .channel_d_enabled = true,
  .channel_e_enabled = true,
  .ramp_rate_per_ms = 1,
};

static const mppt_config_t mppt_cfg = {
  .kp = 0.002f,
  .ki = 0.3f,
  .duty_min = 0,
  .duty_max = 700,
  .po_period_ms = 100U,
  .po_step_mv = 100U,
  .po_arrived_mv = 30U,
  .po_stall_ms = 10U * 100U,
  .seed_fraction = 0.8f,
  .target_min_mv = 2000U,
  .target_max_mv = 30500U,
  .dt_max_ms = 120U,
  .preserve_pi_fraction = true,
};

// Control Phase
typedef enum {
  CONTROL_PHASE_MPPT,
  CONTROL_PHASE_CV,
} control_phase_t;

static control_phase_t current_phase;
static uint8_t channel_mask;

// Provisional AUTO tuning: 48 V target, 1 V hysteresis, existing 50 V shutdown.
#define CV_TARGET_MV 48000U
#define CV_HYSTERESIS_MV 1000U
#define ABS_THRESHOLD_MV 50000U
#define FRESH_MS (3U * TELEM_SWEEP_PERIOD_MS)
// Trial thresholds retained from the thesis modes; these are not component ratings.
#define CURRENT_BACKOFF_A 8.5f
// Conservative trial: 2 duty units per fresh 40 ms sample = 5 percentage points/s.
#define CURRENT_BACKOFF_STEP 2U

// Channel state machine to track plugging and starting.
typedef enum {
  AUTO_CHANNEL_UNPLUGGED = 0,
  AUTO_CHANNEL_PENDING_START,
  AUTO_CHANNEL_ON,
} auto_channel_state_t;

typedef struct {
  auto_channel_state_t state;
  uint32_t plug_time_ms;
  uint32_t last_sample_ms;
  uint16_t requested_duty;
  bool cv_phase;
  pi_t cv_pi;
} auto_channel_t;

static auto_channel_t auto_a;
static auto_channel_t auto_b;
static auto_channel_t auto_c;
static auto_channel_t auto_d;
static auto_channel_t auto_e;

static bool channel_selected(const channel_t *chan) {
  return (channel_mask & (1U << chan->id)) != 0U;
}

static bool channel_readings_ok(const channel_t *chan, uint32_t now) {
  if (!channel_selected(chan)) return true;
  const chan_telem_t *t = &chan->telem;
  return t->valid && now - t->tick_ms <= FRESH_MS &&
    isfinite(t->vin_v) && isfinite(t->iin_a) && isfinite(t->vout_v) && isfinite(t->iout_a) &&
    t->vin_v >= 0.0f && t->vin_v < 35.0f && t->vout_v >= 0.0f && t->vout_v < 50.0f &&
    t->iin_a < 9.5f && t->iout_a < 8.0f && t->iin_a > -10.0f && t->iout_a > -10.0f;
}

static bool readings_ok(void) {
  const uint32_t now = HAL_GetTick();
  return !pwm_faults_present() && sys.vbus_mv >= 32500U && sys.vbus_mv < ABS_THRESHOLD_MV &&
    channel_readings_ok(&channel_a, now) && channel_readings_ok(&channel_b, now) &&
    channel_readings_ok(&channel_c, now) && channel_readings_ok(&channel_d, now) &&
    channel_readings_ok(&channel_e, now);
}

// FSM to deal with channel state transition logic, main logic done in main loop based on state.
static void channel_fsm_service(auto_channel_t *auto_chan, channel_t *chan) {
  if (!channel_selected(chan)) return;
  switch (auto_chan->state) {
    case AUTO_CHANNEL_UNPLUGGED:
      if (chan->telem.vin_v > 5.0) {
        auto_chan->state = AUTO_CHANNEL_PENDING_START;
        auto_chan->plug_time_ms = chan->telem.tick_ms;
      }
      break;
    case AUTO_CHANNEL_PENDING_START:
      if (chan->telem.vin_v <= 5.0f) {
        auto_chan->state = AUTO_CHANNEL_UNPLUGGED;
        auto_chan->plug_time_ms = 0;
      } else if (chan->telem.tick_ms - auto_chan->plug_time_ms >= START_DELAY_MS) {
        // Start at zero even on an energized bus; all subsequent duty passes through the ramp.
        control_stop(chan->id);
        (void)pwm_start(chan->id, 0U);
        if (chan->pwm.op_state == PWM_STATE_RUNNING) {
          mppt_begin(chan->id, &mppt_cfg);
          mppt_restart_search(chan->id);
          pi_init(&auto_chan->cv_pi, 0.002f, 0.3f, 0.0f, mppt_cfg.duty_max);
          auto_chan->cv_pi.last_error = (float)CV_TARGET_MV - sys.vbus_mv;
          pi_track(&auto_chan->cv_pi, 0.0f);
          auto_chan->last_sample_ms = chan->telem.tick_ms;
          auto_chan->requested_duty = 0U;
          auto_chan->cv_phase = current_phase == CONTROL_PHASE_CV;
          auto_chan->state = AUTO_CHANNEL_ON;
        } else {
          auto_chan->state = AUTO_CHANNEL_UNPLUGGED;
          auto_chan->plug_time_ms = 0;
        }
      }
      break;
    case AUTO_CHANNEL_ON:
      if (chan->telem.vin_v < 4.0) {
        auto_chan->state = AUTO_CHANNEL_UNPLUGGED;
        auto_chan->plug_time_ms = 0;
        control_stop(chan->id);
      }
      break;
  }
}

static bool channel_control_service(auto_channel_t *auto_chan, const channel_t *chan) {
  if (!channel_selected(chan) || auto_chan->state != AUTO_CHANNEL_ON) return true;
  if (chan->pwm.op_state != PWM_STATE_RUNNING) return false;
  if (chan->telem.tick_ms != auto_chan->last_sample_ms) {
    uint32_t dt = chan->telem.tick_ms - auto_chan->last_sample_ms;
    auto_chan->last_sample_ms = chan->telem.tick_ms;
    if (dt > FRESH_MS) dt = FRESH_MS;
    const bool cv = current_phase == CONTROL_PHASE_CV;
    if (cv != auto_chan->cv_phase) {
      auto_chan->cv_phase = cv;
      auto_chan->cv_pi.last_error = (float)CV_TARGET_MV - sys.vbus_mv;
      pi_track(&auto_chan->cv_pi, chan->pwm.duty_applied);
      mppt_restart_search(chan->id);
    }
    uint16_t ceiling = mppt_cfg.duty_max;
    if (cv) {
      if (chan->pwm.duty_applied != auto_chan->requested_duty)
        pi_track(&auto_chan->cv_pi, chan->pwm.duty_applied);
      ceiling = (uint16_t)pi_update(&auto_chan->cv_pi, CV_TARGET_MV, sys.vbus_mv, dt);
    }
    const bool backoff = chan->telem.iin_a >= CURRENT_BACKOFF_A;
    if (backoff) {
      const uint16_t reduced = chan->pwm.duty_applied > CURRENT_BACKOFF_STEP ?
        chan->pwm.duty_applied - CURRENT_BACKOFF_STEP : 0U;
      if (reduced < ceiling) ceiling = reduced;
    }
    auto_chan->requested_duty = mppt_service_limited(chan->id, ceiling, cv || backoff);
    if (!cv || backoff || auto_chan->requested_duty < ceiling) {
      auto_chan->cv_pi.last_error = (float)CV_TARGET_MV - sys.vbus_mv;
      pi_track(&auto_chan->cv_pi, auto_chan->requested_duty);
    }
  }
  control_service(chan->id);
  return true;
}

mode_request_result_t mode_auto_begin(void) {
  return mode_auto_begin_channels(31U);
}

mode_request_result_t mode_auto_begin_channels(uint8_t mask) {
  if (!mask || (mask & ~31U)) return MODE_INIT_REFUSED;
  pwm_stop_all();
  channel_mask = mask;
  control_cfg.channel_a_enabled = (mask & 1U) != 0U;
  control_cfg.channel_b_enabled = (mask & 2U) != 0U;
  control_cfg.channel_c_enabled = (mask & 4U) != 0U;
  control_cfg.channel_d_enabled = (mask & 8U) != 0U;
  control_cfg.channel_e_enabled = (mask & 16U) != 0U;
  control_init(&control_cfg);
  auto_a = (auto_channel_t){0};
  auto_b = (auto_channel_t){0};
  auto_c = (auto_channel_t){0};
  auto_d = (auto_channel_t){0};
  auto_e = (auto_channel_t){0};
  if (!readings_ok()) return MODE_INIT_FAULT;
  current_phase = sys.vbus_mv >= CV_TARGET_MV ? CONTROL_PHASE_CV : CONTROL_PHASE_MPPT;
  return MODE_INIT_OK;
}

mode_state_t mode_auto_service(bool stopping) {
  if (stopping) {
    control_stop_all();
    return MODE_STATE_EXIT;
  }
  if (!readings_ok()) {
    control_stop_all();
    return MODE_STATE_FAULTED;
  }
  if (sys.vbus_mv >= CV_TARGET_MV) current_phase = CONTROL_PHASE_CV;
  else if (sys.vbus_mv <= CV_TARGET_MV - CV_HYSTERESIS_MV) current_phase = CONTROL_PHASE_MPPT;

  channel_fsm_service(&auto_a, &channel_a);
  channel_fsm_service(&auto_b, &channel_b);
  channel_fsm_service(&auto_c, &channel_c);
  channel_fsm_service(&auto_d, &channel_d);
  channel_fsm_service(&auto_e, &channel_e);

  if (!channel_control_service(&auto_a, &channel_a) ||
      !channel_control_service(&auto_b, &channel_b) ||
      !channel_control_service(&auto_c, &channel_c) ||
      !channel_control_service(&auto_d, &channel_d) ||
      !channel_control_service(&auto_e, &channel_e)) {
    control_stop_all();
    return MODE_STATE_FAULTED;
  }
  return MODE_STATE_RUNNING;
}
