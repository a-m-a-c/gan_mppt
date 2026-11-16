#ifndef MODE_SINGLE_CHANNEL_MPPT_CV_H
#define MODE_SINGLE_CHANNEL_MPPT_CV_H
#include "mode.h"
#include <stdint.h>
// Mode-specific MPD1 flags; channel identification starts at bit 8.
enum { MPPT_CV_INPUT_LIMITING = 1U << 5, MPPT_CV_CURRENT_BACKOFF = 1U << 6,
       MPPT_CV_PHASE = 1U << 7, MPPT_CV_TRANSITION = 1U << 11 };

mode_request_result_t mode_single_channel_mppt_cv_begin(void);
mode_state_t mode_single_channel_mppt_cv_service(bool stopping);
void mode_single_channel_mppt_cv_end(void);
bool mode_single_channel_mppt_cv_set_target(uint16_t target_mv);
#endif
