#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "mode_single_channel_mppt_cv.h"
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
static unsigned transitions;
static uint16_t raw_flags;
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
void measure_io_set_flags(uint16_t flags) { assert(flags & MEASURE_MPPT_CV); raw_flags = flags; }
bool measure_io_ready(void) { return ready; }
bool measure_io_failed(void) { return io_failed; }
void measure_io_log_mppt(const mppt_status_t *s) { diagnostic = *s; if (s->flags & MPPT_CV_TRANSITION) transitions++; }
void control_init(control_config_t *c) { assert(c->ramp_limit_enabled && c->channel_a_enabled); }
void control_set_duty(uint32_t id, uint16_t duty) { (void)id; assert(duty <= 700); channel_a.pwm.duty_applied = duty; }
void control_service(uint32_t id) { (void)id; }
bool system_command_received(system_commands_t c) {
  assert(c == SYSTEM_COMMAND_START_MEASURE); bool value = start; start = false; return value;
}
static mode_state_t step(unsigned ms, float vin, float vout) {
  now += ms;
  channel_a.telem = (chan_telem_t){.valid=true, .tick_ms=now, .vin_v=vin, .vout_v=vout, .iin_a=5, .iout_a=3};
  return mode_single_channel_mppt_cv_service(false);
}
static void setup(void) {
  mode_single_channel_mppt_cv_end(); now = 0; transitions = 0; starts = 0; fault = start = io_failed = reject_start = false;
  channel_a.pwm.frequency_hz = 500000; sys.vbus_mv = 46000;
  assert(mode_single_channel_mppt_cv_begin() == MODE_INIT_OK);
  assert(channel_a.pwm.frequency_hz == 500000);
}
int main(void) {
  setup();
  assert(mode_single_channel_mppt_cv_set_target(50000));
  assert(!mode_single_channel_mppt_cv_set_target(50001));
  assert(mode_single_channel_mppt_cv_set_target(48000));
  assert(!mode_single_channel_mppt_cv_set_target(50400));
  assert(!mode_single_channel_mppt_cv_set_target(4999));
  step(40,30,43); assert(diagnostic.target_mv == 48000);
  step(2000,30,43); assert(starts == 0); // Explicit start still required.
  start = true; step(1,30,43); step(2000,30,43);
  assert(starts == 1 && channel_a.pwm.duty_applied == 0);
  // Follow the settled input target and check real P&O advances.
  for (int i=0; i<200; i++) {
    float vin = diagnostic.compared_target_mv / 1000.0f;
    step(1,vin,43);
  }
  assert(diagnostic.decisions > 0);
  assert(diagnostic.compared_target_mv >= 14900 && diagnostic.compared_target_mv <= 30500);
  uint32_t before = diagnostic.decisions;
  for (int i=0; i<200; i++) step(1,diagnostic.compared_target_mv/1000.0f,47.8f);
  assert(diagnostic.decisions > before);
  assert(diagnostic.flags & MPPT_CV_INPUT_LIMITING);
  assert(!(diagnostic.flags & MPPT_CV_PHASE));
  uint32_t decisions = diagnostic.decisions;
  step(1,diagnostic.compared_target_mv/1000.0f,47.96f);
  assert(transitions == 0 && !(raw_flags & MEASURE_CV_PHASE));
  uint16_t old = channel_a.pwm.duty_applied;
  step(1,diagnostic.compared_target_mv/1000.0f,48.0f);
  assert(transitions == 1 && (diagnostic.flags & MPPT_CV_PHASE));
  assert(raw_flags & MEASURE_CV_PHASE);
  assert(channel_a.pwm.duty_applied <= old); // CV entry never adds a duty jump.
  uint32_t input_target = diagnostic.compared_target_mv;
  for (int i=0; i<400; i++) step(1,input_target/1000.0f,47.5f);
  assert(transitions == 1 && diagnostic.decisions == decisions);
  assert(diagnostic.compared_target_mv == input_target);
  step(40,input_target/1000.0f,47.001f);
  assert(transitions == 1 && (diagnostic.flags & MPPT_CV_PHASE));
  step(1,input_target/1000.0f,47);
  assert(transitions == 2 && !(diagnostic.flags & MPPT_CV_PHASE));
  assert(!(raw_flags & MEASURE_CV_PHASE));
  assert(diagnostic.decisions == decisions); // No stale comparison at re-entry.
  for (int i=0; i<10; i++) step(1,input_target/1000.0f,43);
  assert(diagnostic.decisions == decisions); // Fresh blanking + averaging required.
  for (int i=0; i<100; i++) step(1,diagnostic.compared_target_mv/1000.0f,43);
  assert(diagnostic.decisions > decisions);
  // No repeated integration or transitions on a stale sample.
  old = channel_a.pwm.duty_applied;
  now++; channel_a.telem.vout_v = 48;
  assert(mode_single_channel_mppt_cv_service(false) == MODE_STATE_RUNNING);
  assert(channel_a.pwm.duty_applied == old && transitions == 2);
  // Faults and STOP release ownership and stop PWM.
  assert(mode_single_channel_mppt_cv_service(true) == MODE_STATE_EXIT);
  assert(!owned && channel_a.pwm.op_state == PWM_STATE_STOPPED);
  setup(); fault=true; assert(step(1,30,43) == MODE_STATE_FAULTED);
  setup(); assert(step(1,30,50.4f) == MODE_STATE_FAULTED);
  setup(); step(1,30,43); now+=11;
  assert(mode_single_channel_mppt_cv_service(false) == MODE_STATE_FAULTED);
  setup(); assert(step(3600000,30,43) == MODE_STATE_FAULTED);
  setup(); assert(step(1,NAN,43) == MODE_STATE_FAULTED);
  setup(); io_failed=true; assert(step(1,30,43) == MODE_STATE_FAULTED);
  setup(); sys.vbus_mv=50400; assert(step(1,30,43) == MODE_STATE_FAULTED);
  // A low Vin/unreachable seed never starts; pending target wins at boundary.
  setup(); start=true; step(1,12,43); step(2000,12,43); assert(starts==0);
  setup(); start=true; step(1,30,43); step(1999,30,43);
  assert(mode_single_channel_mppt_cv_set_target(29000));
  step(1,30,43); assert(starts==0 && diagnostic.target_mv==29000);
  assert(mode_single_channel_mppt_cv_service(true)==MODE_STATE_EXIT);
  puts("Combined MPPT CV checks passed");
}
