#ifndef MODE_EFFICIENCY_H
#define MODE_EFFICIENCY_H
#include "mode.h"
#include <stdint.h>

mode_request_result_t mode_efficiency_begin(void);
mode_state_t mode_efficiency_service(bool stopping);
void mode_efficiency_end(void);
bool mode_efficiency_set_target(uint16_t target_mv);
#endif
