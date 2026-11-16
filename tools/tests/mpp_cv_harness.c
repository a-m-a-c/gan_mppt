#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "mode_single_channel_mpp_cv.h"
#include "channel.h"
#include "system.h"
#include "control.h"
#include "command.h"
#include "measure_io.h"
#include "mppt_v1.h"
#include "pwm.h"

channel_t channel_a;
system_t sys;
static uint32_t now;
static bool owned, ready, start, fault, io_failed, reject_start;
static unsigned starts;
static mppt_status_t diagnostic;
uint32_t HAL_GetTick(void) { return now; }
channel_t *channel_by_id(uint32_t id) { assert(id == CHANNEL_A); return &channel_a; }
bool pwm_faults_present(void) { return fault; }
void pwm_stop_all(void) { channel_a.pwm.op_state = PWM_STATE_STOPPED; }
void pwm_set_frequency(uint32_t id, uint32_t hz) { (void)id; channel_a.pwm.frequency_hz = hz; }
bool pwm_start(uint32_t id, uint16_t duty) {
  (void)id; assert(duty == 0);
  if (reject_start) return false;
  starts++;
  channel_a.pwm.op_state = PWM_STATE_RUNNING; channel_a.pwm.duty_applied = duty; return true;
}
bool measure_io_begin(uint32_t id) { (void)id; owned = ready = true; return true; }
void measure_io_end(void) { owned = ready = false; }
void measure_io_set_flags(uint16_t flags) { assert(flags & MEASURE_MPP_CV); }
bool measure_io_ready(void) { return ready; }
bool measure_io_failed(void) { return io_failed; }
void measure_io_log_mppt(const mppt_status_t *s) { diagnostic = *s; }
void control_init(control_config_t *c) { assert(c->ramp_limit_enabled && c->channel_a_enabled); }
void control_set_duty(uint32_t id, uint16_t duty) { (void)id; assert(duty <= 700); channel_a.pwm.duty_applied = duty; }
void control_service(uint32_t id) { (void)id; }
bool system_command_received(system_commands_t c) {
  assert(c == SYSTEM_COMMAND_START_MEASURE); bool value = start; start = false; return value;
}
static mode_state_t step(unsigned ms, float vin) {
  now += ms;
  channel_a.telem = (chan_telem_t){.valid=true, .tick_ms=now, .vin_v=vin, .vout_v=46, .iin_a=5, .iout_a=3};
  return mode_single_channel_mpp_cv_service(false);
}
static void setup(void) {
  mode_single_channel_mpp_cv_end(); now = 0; starts = 0; fault = start = io_failed = reject_start = false;
  channel_a.pwm.frequency_hz = 500000; sys.vbus_mv = 46000;
  assert(mode_single_channel_mpp_cv_begin() == MODE_INIT_OK);
  assert(channel_a.pwm.frequency_hz == 500000);
}
int main(void) {
  assert(!mode_single_channel_mpp_cv_set_target(48000));
  setup();
  assert(!mode_single_channel_mpp_cv_set_target(50400));
  assert(mode_single_channel_mpp_cv_set_target(48000)); step(1, 27);
  assert(diagnostic.target_mv == 48000 && diagnostic.error_mv == 2000);
  for (int i=0; i<60; i++) step(40, 27);
  assert(starts == 0);
  start = true; step(1, 27);
  for (int i=0; i<50; i++) step(40, 27);
  assert(starts == 1);
  for (int i=0; i<100; i++) step(1, 27);
  uint16_t old = channel_a.pwm.duty_applied;
  assert(old > 0);
  now++; channel_a.telem.tick_ms = now; channel_a.telem.vout_v = 49;
  assert(mode_single_channel_mpp_cv_service(false) == MODE_STATE_RUNNING);
  assert(channel_a.pwm.duty_applied < old);
  old = channel_a.pwm.duty_applied;
  now++; // No fresh sample: do not integrate it twice.
  assert(mode_single_channel_mpp_cv_service(false) == MODE_STATE_RUNNING);
  assert(channel_a.pwm.duty_applied == old);
  channel_a.telem.tick_ms = now; channel_a.telem.iin_a = 8.6f;
  now++;
  assert(mode_single_channel_mpp_cv_service(false) == MODE_STATE_RUNNING);
  assert(channel_a.pwm.duty_applied <= (old > 2 ? old-2 : 0));
  assert(mode_single_channel_mpp_cv_service(true) == MODE_STATE_EXIT);
  assert(!owned && channel_a.pwm.op_state == PWM_STATE_STOPPED);
  setup(); assert(mode_single_channel_mpp_cv_set_target(48000)); step(1, 12);
  start = true; step(1,12);
  for (int i=0; i<60; i++) step(40,12);
  assert(starts == 0); // 48 V is unreachable with 12 V and the 70% ceiling.
  setup(); fault = true; assert(step(1,27) == MODE_STATE_FAULTED); assert(!owned);
  setup(); step(1,27); now += 11;
  assert(mode_single_channel_mpp_cv_service(false) == MODE_STATE_FAULTED);
  setup(); assert(step(600000,27) == MODE_STATE_FAULTED);
  setup(); assert(step(1,NAN) == MODE_STATE_FAULTED);
  setup(); step(1,27); channel_a.telem.vout_v = 50.4f;
  assert(mode_single_channel_mpp_cv_service(false) == MODE_STATE_FAULTED);
  setup(); sys.vbus_mv = 50400; assert(step(1,27) == MODE_STATE_FAULTED);
  setup(); start = true; assert(mode_single_channel_mpp_cv_service(true) == MODE_STATE_EXIT);
  assert(starts == 0 && !owned);
  // A target arriving at the startup boundary must be checked before PWM starts.
  setup(); assert(mode_single_channel_mpp_cv_set_target(48000)); step(1, 27);
  start = true; step(1, 27);
  step(1999, 27); assert(starts == 0);
  assert(mode_single_channel_mpp_cv_set_target(26000)); step(1, 27);
  assert(starts == 0); // Target is now below Vin; startup must remain gated.
  assert(diagnostic.target_mv == 26000);
  for (int i=0; i<60; i++) step(40, 27);
  assert(starts == 0);
  assert(mode_single_channel_mpp_cv_set_target(48000)); step(1, 27);
  assert(starts == 0);
  step(1999, 27); assert(starts == 0);
  step(1, 27); assert(starts == 1);
  // Target and release in one pass must work, including an unchanged HAL tick.
  setup(); step(1,27);
  assert(mode_single_channel_mpp_cv_set_target(48000)); start = true;
  assert(mode_single_channel_mpp_cv_service(false) == MODE_STATE_RUNNING);
  assert(diagnostic.target_mv == 48000 && (diagnostic.flags & MPPT_UPDATED));
  step(2000,27); assert(starts == 1);
  channel_a.pwm.op_state = PWM_STATE_STOPPED;
  assert(step(1,27) == MODE_STATE_FAULTED); assert(!owned);
  setup(); io_failed = true;
  assert(step(1,27) == MODE_STATE_FAULTED); assert(!owned);
  setup(); ready = false;
  assert(step(1000,27) == MODE_STATE_RUNNING);
  assert(step(1,27) == MODE_STATE_FAULTED); assert(!owned);
  setup(); assert(mode_single_channel_mpp_cv_set_target(48000));
  start = true; step(1,27); reject_start = true;
  assert(step(2000,27) == MODE_STATE_FAULTED);
  assert(starts == 0 && !owned && channel_a.pwm.op_state == PWM_STATE_STOPPED);
  // Input software trip removed; hardware fault remains authoritative.
  setup(); step(1,27); channel_a.telem.iin_a = 9.6f;
  assert(mode_single_channel_mpp_cv_service(false) == MODE_STATE_RUNNING);
  fault = true;
  assert(mode_single_channel_mpp_cv_service(false) == MODE_STATE_FAULTED);
  assert(!owned && channel_a.pwm.op_state == PWM_STATE_STOPPED);
  // The input loop must defeat feed-forward when the source collapses.
  setup(); assert(mode_single_channel_mpp_cv_set_target(48000));
  start = true; step(1,27); step(2000,27);
  assert(channel_a.pwm.duty_applied == 0);
  channel_a.pwm.duty_applied = 200;
  now++; channel_a.telem.tick_ms = now; channel_a.telem.vout_v = 48;
  assert(mode_single_channel_mpp_cv_service(false) == MODE_STATE_RUNNING);
  assert(channel_a.pwm.duty_applied == 200);
  now += 40; channel_a.telem.tick_ms = now;
  channel_a.telem.vin_v = 24; channel_a.telem.vout_v = 46;
  assert(mode_single_channel_mpp_cv_service(false) == MODE_STATE_RUNNING);
  assert(channel_a.pwm.duty_applied < 200);
  assert(diagnostic.flags & MPP_CV_INPUT_LIMITING);
  // Sustained power shortage cannot wind up the output loop.
  for (int i=0; i<400; i++) step(1,24);
  assert(channel_a.pwm.duty_applied == 0);
  old = channel_a.pwm.duty_applied;
  now++; channel_a.telem.vin_v = 27; // Stale sample: neither loop updates.
  assert(mode_single_channel_mpp_cv_service(false) == MODE_STATE_RUNNING);
  assert(channel_a.pwm.duty_applied == old);
  now++; channel_a.telem.tick_ms = now;
  channel_a.telem.vout_v = 49;
  assert(mode_single_channel_mpp_cv_service(false) == MODE_STATE_RUNNING);
  assert(channel_a.pwm.duty_applied == 0); // No wound-up recovery pulse.
  for (int i=0; i<200; i++) step(1,27);
  assert(channel_a.pwm.duty_applied > 0);
  // Current backoff may only reduce the min-selected command.
  channel_a.pwm.duty_applied = 200;
  now += 40; channel_a.telem.tick_ms = now;
  channel_a.telem.vin_v = 20; channel_a.telem.iin_a = 8.6f;
  assert(mode_single_channel_mpp_cv_service(false) == MODE_STATE_RUNNING);
  assert(channel_a.pwm.duty_applied < 198);
  assert(diagnostic.flags & MPP_CV_INPUT_LIMITING);
  assert(diagnostic.flags & MPP_CV_CURRENT_BACKOFF);
  // Startup also requires headroom above the fixed input floor.
  setup(); assert(mode_single_channel_mpp_cv_set_target(48000));
  start = true; step(1,25); step(2000,25);
  assert(starts == 0);
  puts("Output CV checks passed");
}
