#include "mode_solar_five.h"
#include "mode_auto.h"
#include "channel.h"
#include "system.h"
#include "pwm.h"
#include "main.h"
#include <math.h>

#define MAX_DUTY 700U
#define BASELINE_MS 2000U
#define RECOVER_MS 2000U
#define FRESH_MS 120U // Three normal 40 ms sensor intervals.
#define ENDPOINT_MS 200U // More than four averaged sensor cycles at the final duty.
static uint16_t minimum_mv = 10000U, sweep_seconds = 30U, run_seconds = 60U;
static bool owned;
static solar_phase_t phase;
static uint32_t entered_ms, phase_ms, elapsed_ms;
static uint32_t last_sample[CHANNEL_COUNT];
static uint8_t done_mask, limited_mask;
static uint8_t selected_mask = 31U;

bool mode_solar_five_configure(uint16_t min_mv, uint16_t sweep_s, uint16_t run_s) {
  return mode_solar_five_configure_channels(min_mv, sweep_s, run_s, 31U);
}

bool mode_solar_five_configure_channels(uint16_t min_mv, uint16_t sweep_s, uint16_t run_s, uint8_t mask) {
  if (!mask || (mask & ~31U)) return false;
  if (owned || min_mv < 2000U || min_mv > 30500U ||
      sweep_s < 30U || sweep_s > 120U || run_s < 1U || run_s > 600U) return false;
  selected_mask = mask;
  minimum_mv = min_mv;
  sweep_seconds = sweep_s;
  run_seconds = run_s;
  return true;
}

static bool readings_ok(uint32_t now) {
  if (pwm_faults_present() || sys.vbus_mv < 35000U || sys.vbus_mv >= 50400U) return false;
  for (uint32_t i = 0; i < CHANNEL_COUNT; i++) {
    if (!(selected_mask & (1U << i))) continue;
    const chan_telem_t *t = &channel_by_id(i)->telem;
    if (!t->valid || now - t->tick_ms > FRESH_MS ||
        !isfinite(t->vin_v) || !isfinite(t->iin_a) ||
        !isfinite(t->vout_v) || !isfinite(t->iout_a) ||
        t->vin_v < 0 || t->vin_v >= 35 || t->vout_v < 0 || t->vout_v >= 50.4f ||
        t->iin_a >= 9.5f || t->iout_a >= 8.0f || t->iin_a <= -10 || t->iout_a <= -10) return false;
  }
  return true;
}

void mode_solar_five_end(void) {
  if (!owned) return;
  pwm_stop_all();
  elapsed_ms = HAL_GetTick() - entered_ms;
  if (phase < SOLAR_DONE) phase = SOLAR_FAULT;
  owned = false;
}

static mode_state_t finish(solar_phase_t terminal) {
  phase = terminal;
  mode_solar_five_end();
  return terminal == SOLAR_FAULT ? MODE_STATE_FAULTED : MODE_STATE_EXIT;
}

mode_request_result_t mode_solar_five_begin(void) {
  pwm_stop_all();
  entered_ms = phase_ms = HAL_GetTick();
  elapsed_ms = 0U;
  done_mask = limited_mask = 0U;
  owned = true;
  phase = SOLAR_BASELINE;
  if (!readings_ok(entered_ms)) {
    finish(SOLAR_FAULT);
    return MODE_INIT_FAULT;
  }
  for (uint32_t i = 0; i < CHANNEL_COUNT; i++) last_sample[i] = channel_by_id(i)->telem.tick_ms;
  return MODE_INIT_OK;
}

mode_state_t mode_solar_five_service(bool stopping) {
  if (!owned) return MODE_STATE_EXIT;
  const uint32_t now = HAL_GetTick();
  elapsed_ms = now - entered_ms;
  if (stopping) return finish(SOLAR_CANCELLED);
  // Baseline + sweep + endpoint + recovery + auto, with 5 s scheduling margin.
  if (!readings_ok(now) || elapsed_ms > (sweep_seconds + run_seconds + 9U) * 1000U)
    return finish(SOLAR_FAULT);
  if (phase == SOLAR_BASELINE && now - phase_ms >= BASELINE_MS) {
    for (uint32_t i = 0; i < CHANNEL_COUNT; i++) {
      if (!(selected_mask & (1U << i))) continue;
      const channel_t *ch = channel_by_id(i);
      const uint8_t bit = (uint8_t)(1U << i);
      if (fabsf(ch->telem.iin_a) > 0.5f || fabsf(ch->telem.iout_a) > 0.5f)
        return finish(SOLAR_FAULT);
      if (ch->telem.vin_v * 1000.0f <= minimum_mv) {
        done_mask |= bit;
        limited_mask |= bit;
      } else if (!pwm_start(i, 0U)) return finish(SOLAR_FAULT);
    }
    phase = SOLAR_SWEEP;
    phase_ms = now;
  } else if (phase == SOLAR_SWEEP) {
    const uint32_t sweep_ms = sweep_seconds * 1000U;
    const uint32_t age = now - phase_ms;
    const uint16_t requested = age >= sweep_ms ? MAX_DUTY : (uint16_t)(age * MAX_DUTY / sweep_ms);
    for (uint32_t i = 0; i < CHANNEL_COUNT; i++) {
      channel_t *ch = channel_by_id(i);
      const uint8_t bit = (uint8_t)(1U << i);
      if (!(selected_mask & bit) || (done_mask & bit)) continue;
      if (ch->pwm.op_state != PWM_STATE_RUNNING) return finish(SOLAR_FAULT);
      if (ch->telem.tick_ms == last_sample[i]) continue;
      last_sample[i] = ch->telem.tick_ms;
      if (ch->telem.vin_v * 1000.0f <= minimum_mv) {
        done_mask |= bit;
        pwm_stop(i);
      } else if (age >= sweep_ms + ENDPOINT_MS) {
        done_mask |= bit;
        limited_mask |= bit;
        pwm_stop(i);
      } else {
        // At most 0.1 percentage point per fresh observation; 700*40 ms = 28 s.
        uint16_t duty = requested;
        if (duty > ch->pwm.duty_applied + 1U) duty = ch->pwm.duty_applied + 1U;
        if (!pwm_set_duty_cycle(i, duty)) return finish(SOLAR_FAULT);
      }
    }
    if (age >= sweep_ms + ENDPOINT_MS) {
      pwm_stop_all();
      phase = SOLAR_RECOVER;
      phase_ms = now;
    }
  } else if (phase == SOLAR_RECOVER && now - phase_ms >= RECOVER_MS) {
    if (mode_auto_begin_channels(selected_mask) != MODE_INIT_OK) return finish(SOLAR_FAULT);
    phase = SOLAR_AUTO;
    phase_ms = now;
  } else if (phase == SOLAR_AUTO) {
    if (now - phase_ms >= run_seconds * 1000U) return finish(SOLAR_DONE);
    if (mode_auto_service(false) != MODE_STATE_RUNNING) return finish(SOLAR_FAULT);
  }
  return MODE_STATE_RUNNING;
}

uint64_t mode_solar_five_status(void) {
  uint8_t running_mask = 0U;
  for (uint32_t i = 0; i < CHANNEL_COUNT; i++)
    if (channel_by_id(i)->pwm.op_state == PWM_STATE_RUNNING) running_mask |= (uint8_t)(1U << i);
  return (uint64_t)phase | ((uint64_t)done_mask << 8) | ((uint64_t)limited_mask << 16) |
    ((uint64_t)running_mask << 24) | ((uint64_t)elapsed_ms << 32);
}
