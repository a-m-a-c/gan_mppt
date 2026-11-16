#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "mode_solar_five.h"
#include "mode_auto.h"
#include "channel.h"
#include "system.h"
#include "pwm.h"
static channel_t channels[CHANNEL_COUNT];
system_t sys;
static uint32_t now;
static bool fault;
static unsigned auto_started, auto_serviced;
uint32_t HAL_GetTick(void) { return now; }
channel_t *channel_by_id(uint32_t id) { assert(id<CHANNEL_COUNT); return &channels[id]; }
bool pwm_faults_present(void) { return fault; }
void pwm_stop(uint32_t id) { channels[id].pwm.op_state=PWM_STATE_STOPPED; channels[id].pwm.duty_applied=0; }
void pwm_stop_all(void) { for(unsigned i=0;i<CHANNEL_COUNT;i++)pwm_stop(i); }
bool pwm_start(uint32_t id,uint16_t duty) { assert(duty==0);channels[id].pwm.op_state=PWM_STATE_RUNNING;return true; }
bool pwm_set_duty_cycle(uint32_t id,uint16_t duty) {
 assert(duty<=700);assert(duty<=channels[id].pwm.duty_applied+1);
 channels[id].pwm.duty_applied=duty;return true;
}
mode_request_result_t mode_auto_begin_channels(uint8_t mask) { assert(mask==1 || mask==31);auto_started++;return MODE_INIT_OK; }
mode_state_t mode_auto_service(bool stopping) { assert(!stopping);auto_serviced++;return MODE_STATE_RUNNING; }
static void fresh(void) { for(unsigned i=0;i<CHANNEL_COUNT;i++)channels[i].telem.tick_ms=now; }
static mode_state_t step(uint32_t ms) { now+=ms;fresh();return mode_solar_five_service(false); }
static void setup(void) {
 mode_solar_five_end();now=0;fault=false;auto_started=auto_serviced=0;sys.vbus_mv=48000;
 for(unsigned i=0;i<CHANNEL_COUNT;i++)channels[i].telem=(chan_telem_t){.valid=true,.vin_v=30,.vout_v=48};
 assert(mode_solar_five_configure(12000,30,1));
 assert(mode_solar_five_begin()==MODE_INIT_OK);
}
int main(void) {
 assert(!mode_solar_five_configure(12000,29,60));
 setup();assert(!mode_solar_five_configure(12000,30,2));
 assert(step(2000)==MODE_STATE_RUNNING);
 for(unsigned k=0;k<750;k++) {
   if(k==500)channels[0].telem.vin_v=12;
   assert(step(40)==MODE_STATE_RUNNING);
 }
 assert(channels[0].pwm.op_state==PWM_STATE_STOPPED);
 assert(channels[1].pwm.duty_applied==700);
 step(200);assert((mode_solar_five_status()&255)==SOLAR_RECOVER);
 assert(((mode_solar_five_status()>>8)&31)==31);
 assert(((mode_solar_five_status()>>16)&31)==30);
 step(2000);assert(auto_started==1);step(40);assert(auto_serviced==1);
 assert(step(960)==MODE_STATE_EXIT);
 assert((mode_solar_five_status()&255)==SOLAR_DONE);
 assert(((mode_solar_five_status()>>24)&31)==0);
 for(unsigned phase=0;phase<4;phase++) {
   setup();if(phase>=1)step(2000);if(phase>=2)step(30200);if(phase>=3)step(2000);
   assert(mode_solar_five_service(true)==MODE_STATE_EXIT);
   assert((mode_solar_five_status()&255)==SOLAR_CANCELLED);
   for(unsigned i=0;i<5;i++)assert(channels[i].pwm.op_state==PWM_STATE_STOPPED);
 }
 setup();channels[3].telem.iin_a=9.6f;assert(step(40)==MODE_STATE_FAULTED);
 setup();channels[2].telem.vin_v=NAN;assert(step(40)==MODE_STATE_FAULTED);
 setup();now=121;assert(mode_solar_five_service(false)==MODE_STATE_FAULTED);
 setup();fault=true;assert(step(40)==MODE_STATE_FAULTED);
 setup();assert(step(40001)==MODE_STATE_FAULTED);
 setup();channels[4].telem.vin_v=0;step(2000);assert(((mode_solar_five_status()>>16)&16)!=0);
 mode_solar_five_end();assert((mode_solar_five_status()&255)==SOLAR_FAULT);
 puts("Solar sequence checks passed");
}
