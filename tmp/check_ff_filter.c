#include <stdint.h>
#include <math.h>
#include <assert.h>
#define PWM_DUTY_SCALE 1000
#define MPPT_CV_DUTY_MAX 700
static float feedforward_vin[5];
static uint8_t feedforward_index, feedforward_count;
static uint16_t target_mv=45500;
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


int main(void) {
 for(int i=0;i<5;i++) assert(fabsf(input_feedforward(30)-(1000*(1-30/45.5f)))<.001f);
 for(int i=1;i<=5;i++) assert(fabsf(input_feedforward(25)-(1000*(1-(30-i)/45.5f)))<.001f);
 feedforward_index=feedforward_count=0;
 assert(fabsf(input_feedforward(20)-(1000*(1-20/45.5f)))<.001f);
 for(int i=0;i<5;i++) input_feedforward(1);
 assert(input_feedforward(1)==700);
 for(int i=0;i<5;i++) input_feedforward(50);
 assert(input_feedforward(50)==0);
}
