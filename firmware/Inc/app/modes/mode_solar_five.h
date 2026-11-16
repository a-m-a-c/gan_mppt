#ifndef MODE_SOLAR_FIVE_H
#define MODE_SOLAR_FIVE_H
#include "mode.h"
#include <stdint.h>

typedef enum {
  SOLAR_IDLE, SOLAR_BASELINE, SOLAR_SWEEP, SOLAR_RECOVER, SOLAR_AUTO,
  SOLAR_DONE, SOLAR_FAULT, SOLAR_CANCELLED
} solar_phase_t;

bool mode_solar_five_configure(uint16_t min_mv, uint16_t sweep_s, uint16_t run_s);
bool mode_solar_five_configure_channels(uint16_t min_mv, uint16_t sweep_s, uint16_t run_s, uint8_t mask);
mode_request_result_t mode_solar_five_begin(void);
mode_state_t mode_solar_five_service(bool stopping);
void mode_solar_five_end(void);
uint64_t mode_solar_five_status(void);
#endif
