#ifndef MODE_AUTO_H
#define MODE_AUTO_H

#include "mode.h"
#include <stdint.h>

mode_request_result_t mode_auto_begin(void);
// Bits 0..4 select A..E; zero and unknown bits are refused.
mode_request_result_t mode_auto_begin_channels(uint8_t mask);

mode_state_t mode_auto_service(bool stopping);

#endif
