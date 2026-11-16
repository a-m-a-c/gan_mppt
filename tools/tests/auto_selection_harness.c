#include <assert.h>
#include <stdio.h>
#include "mode_auto.h"
#include "channel.h"
#include "system.h"
#include "control.h"
#include "mppt_v1.h"
channel_t channel_a,channel_b,channel_c,channel_d,channel_e;
system_t sys;
static unsigned started,serviced;
static control_config_t *cfg;
void control_init(control_config_t *c) { cfg=c; }
void control_stop_all(void) {}
void control_stop(uint32_t id) { (void)id; }
void control_start(uint32_t id) {
 started |= 1U<<id;
 channel_t *channels[]={&channel_a,&channel_b,&channel_c,&channel_d,&channel_e};
 channels[id]->pwm.op_state=PWM_STATE_RUNNING;
}
void control_service(uint32_t id) { serviced |= 1U<<id; }
void mppt_begin(uint32_t id,const mppt_config_t *c) { (void)id;assert(c->kp==.001f && c->ki==.15f); }
void mppt_service(uint32_t id) { serviced |= 1U<<id; }
int main(void) {
 channel_t *channels[]={&channel_a,&channel_b,&channel_c,&channel_d,&channel_e};
 sys.vbus_mv=48000;
 for(unsigned i=0;i<5;i++){channels[i]->id=i;channels[i]->telem.vin_v=27;}
 assert(mode_auto_begin_channels(1)==MODE_INIT_OK);
 assert(cfg->channel_a_enabled && !cfg->channel_b_enabled && !cfg->channel_e_enabled);
 mode_auto_service(false);
 for(unsigned i=0;i<5;i++)channels[i]->telem.tick_ms=2000;
 mode_auto_service(false);
 assert(started==1 && serviced==1);
 started=serviced=0;
 assert(mode_auto_begin()==MODE_INIT_OK);
 assert(cfg->channel_a_enabled && cfg->channel_b_enabled && cfg->channel_e_enabled);
 mode_auto_service(false);
 for(unsigned i=0;i<5;i++)channels[i]->telem.tick_ms=4000;
 mode_auto_service(false);
 assert(started==31 && serviced==31);
 assert(mode_auto_begin_channels(0)==MODE_INIT_REFUSED);
 assert(mode_auto_begin_channels(32)==MODE_INIT_REFUSED);
 puts("Auto channel selection checks passed");
}
