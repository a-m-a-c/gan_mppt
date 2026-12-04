#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "mode_auto.c"
#include "mppt_v1.c"
#include "control.c"

channel_t channel_a, channel_b, channel_c, channel_d, channel_e;
system_t sys;
static uint32_t clock_ms;
static bool hardware_fault;
static unsigned started;
uint32_t HAL_GetTick(void) { return clock_ms; }
channel_t *channel_by_id(uint32_t id) {
  channel_t *channels[] = {&channel_a, &channel_b, &channel_c, &channel_d, &channel_e};
  assert(id < CHANNEL_COUNT);
  return channels[id];
}
bool pwm_faults_present(void) { return hardware_fault; }
bool pwm_start(uint32_t id, uint16_t duty) {
  assert(duty == 0U);
  if (hardware_fault) return false;
  channel_t *ch = channel_by_id(id);
  ch->pwm.op_state = PWM_STATE_RUNNING;
  ch->pwm.duty_applied = duty;
  started |= 1U << id;
  return true;
}
bool pwm_set_duty_cycle(uint32_t id, uint16_t duty) {
  assert(duty <= 700U);
  channel_by_id(id)->pwm.duty_applied = duty;
  return true;
}
void pwm_stop(uint32_t id) { channel_by_id(id)->pwm.op_state = PWM_STATE_STOPPED; }
void pwm_stop_all(void) { for (unsigned i=0; i<CHANNEL_COUNT; i++) pwm_stop(i); }
static void reset(uint32_t tick) {
  clock_ms = tick;
  hardware_fault = false;
  started = 0;
  sys.vbus_mv = 46000;
  for (unsigned i=0; i<CHANNEL_COUNT; i++) {
    *channel_by_id(i) = (channel_t){.id=i,
      .telem={.valid=true,.vin_v=27,.iin_a=4,.vout_v=46,.iout_a=2,.tick_ms=tick},
      .pwm={.op_state=PWM_STATE_STOPPED}};
  }
}
static void fresh(void) {
  for (unsigned i=0; i<CHANNEL_COUNT; i++) channel_by_id(i)->telem.tick_ms = clock_ms;
}
static void run_ms(unsigned duration) {
  for (unsigned i=0; i<duration; i++) {
    clock_ms++;
    if (clock_ms % 40 == 0) fresh();
    assert(mode_auto_service(false) == MODE_STATE_RUNNING);
  }
}
static void begin(uint8_t mask) {
  reset(0);
  assert(mode_auto_begin_channels(mask) == MODE_INIT_OK);
  assert(mode_auto_service(false) == MODE_STATE_RUNNING);
  run_ms(2040);
  assert(started == mask);
}
static void stopped(void) {
  for (unsigned i=0; i<CHANNEL_COUNT; i++) assert(channel_by_id(i)->pwm.op_state != PWM_STATE_RUNNING);
}
int main(void) {
  begin(1);
  assert(channel_b.pwm.op_state == PWM_STATE_STOPPED);
  run_ms(1200);
  assert(mppt_a.status.decisions > 0);
  assert(mode_auto_service(true) == MODE_STATE_EXIT);
  stopped();
  assert(mode_auto_begin_channels(0) == MODE_INIT_REFUSED);
  assert(mode_auto_begin_channels(32) == MODE_INIT_REFUSED);
  assert(mode_auto_begin() == MODE_INIT_OK);
  assert(channel_mask == 31);
  run_ms(2080);
  assert(started == 31);

  begin(1);
  channel_a.pwm.duty_applied = 400;
  auto_a.requested_duty = 400;
  sys.vbus_mv = 48000;
  clock_ms += 40; fresh();
  assert(mode_auto_service(false) == MODE_STATE_RUNNING);
  assert(auto_a.cv_phase && auto_a.requested_duty == 400);
  unsigned decisions = mppt_a.status.decisions;
  sys.vbus_mv = 48500;
  run_ms(400);
  assert(auto_a.requested_duty < 400);
  assert(mppt_a.status.decisions == decisions);
  sys.vbus_mv = 47500;
  run_ms(40);
  assert(auto_a.cv_phase);
  sys.vbus_mv = 47000;
  run_ms(40);
  assert(!auto_a.cv_phase && mppt_a.vin_po.first_step);
  assert(mppt_a.status.decisions == decisions);
  run_ms(1200);
  assert(mppt_a.status.decisions > decisions);

  begin(1);
  channel_a.pwm.duty_applied = 400;
  auto_a.requested_duty = 400;
  channel_a.telem.iin_a = 8.5f;
  clock_ms += 40; fresh();
  assert(mode_auto_service(false) == MODE_STATE_RUNNING);
  assert(auto_a.requested_duty <= 398);
  uint16_t request = auto_a.requested_duty;
  decisions = mppt_a.status.decisions;
  run_ms(20);
  assert(auto_a.requested_duty == request);
  assert(mppt_a.status.decisions == decisions);
  run_ms(400);
  assert(auto_a.requested_duty < request);
  channel_a.telem.iin_a = 4;
  run_ms(1200);
  assert(mppt_a.status.decisions > decisions);

  begin(31);
  for (unsigned i=0; i<CHANNEL_COUNT; i++) channel_by_id(i)->pwm.duty_applied=400;
  auto_a.requested_duty=auto_b.requested_duty=auto_c.requested_duty=400;
  auto_d.requested_duty=auto_e.requested_duty=400;
  sys.vbus_mv=48000;
  clock_ms+=40; fresh();
  assert(mode_auto_service(false)==MODE_STATE_RUNNING);
  assert(auto_a.cv_phase && auto_b.cv_phase && auto_c.cv_phase && auto_d.cv_phase && auto_e.cv_phase);
  channel_c.telem.iin_a=8.5f;
  clock_ms+=40; fresh();
  assert(mode_auto_service(false)==MODE_STATE_RUNNING);
  assert(auto_c.requested_duty<=398 && auto_a.requested_duty==400 && auto_e.requested_duty==400);
  reset(0);
  sys.vbus_mv=48500;
  assert(mode_auto_begin_channels(1)==MODE_INIT_OK);
  run_ms(2120);
  assert(auto_a.cv_phase && auto_a.requested_duty==0 && mppt_a.status.decisions==0);
  reset(0);
  channel_b.telem.valid=false;
  assert(mode_auto_begin_channels(1)==MODE_INIT_OK);
  assert(mode_auto_begin()==MODE_INIT_FAULT);
  stopped();

  for (unsigned fault=0; fault<9; fault++) {
    begin(31);
    switch (fault) {
      case 0: channel_c.telem.valid=false; break;
      case 1: channel_c.telem.vin_v=NAN; break;
      case 2: channel_d.telem.iout_a=INFINITY; break;
      case 3: clock_ms+=121; break;
      case 4: sys.vbus_mv=0; break;
      case 5: sys.vbus_mv=50000; break;
      case 6: channel_e.telem.iin_a=9.5f; break;
      case 7: hardware_fault=true; break;
      case 8: channel_b.pwm.op_state=PWM_STATE_STOPPED; break;
    }
    assert(mode_auto_service(false) == MODE_STATE_FAULTED);
    stopped();
  }
  begin(1);
  channel_b.telem.valid=false;
  channel_b.telem.vin_v=NAN;
  run_ms(40);
  channel_a.telem.vin_v=3;
  run_ms(40);
  assert(channel_a.pwm.op_state == PWM_STATE_STOPPED);
  channel_a.telem.vin_v=27;
  run_ms(2080);
  assert(channel_a.pwm.op_state == PWM_STATE_RUNNING);
  reset(UINT32_MAX-1000U);
  assert(mode_auto_begin_channels(1)==MODE_INIT_OK);
  assert(mode_auto_service(false)==MODE_STATE_RUNNING);
  run_ms(2120);
  assert(started==1);
  puts("AUTO control checks passed");
}
