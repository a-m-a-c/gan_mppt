#ifndef MODE_SINGLE_CHANNEL_MPP_CV_H
#define MODE_SINGLE_CHANNEL_MPP_CV_H
#include "mode.h"
#include <stdint.h>
// Mode-specific MPD1 flags; channel identification starts at bit 8.
enum { MPP_CV_INPUT_LIMITING = 1U << 5, MPP_CV_CURRENT_BACKOFF = 1U << 6 };

mode_request_result_t mode_single_channel_mpp_cv_begin(void);
mode_state_t mode_single_channel_mpp_cv_service(bool stopping);
void mode_single_channel_mpp_cv_end(void);
bool mode_single_channel_mpp_cv_set_target(uint16_t target_mv);
#endif
