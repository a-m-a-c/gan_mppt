#include "mode.h"
#include <stdbool.h>

#include "mode_auto.h"
#include "mode_solar_five.h"
#include "mode_measure.h"
#include "mode_measure_iv_sweep.h"
#include "mode_manual_duty.h"
#include "mode_pi_test.h"
#include "mode_single_channel_mpp_cv.h"
#include "mode_single_channel_mppt_cv.h"
#include "mode_efficiency.h"
#include "mode_single_ch_iv_sweep.h"
#include "mode_single_ch_mppt.h"
#include "mode_single_ch_5_mppt.h"
#include "mode_dual_ch_mppt.h"

static mode_t active_mode = MODE_NONE;
static bool stopping = false;

mode_request_result_t mode_begin(mode_t mode) {
  active_mode = mode;
  stopping = false;

  switch (mode) {
    case MODE_EFFICIENCY:
      return mode_efficiency_begin();
    case MODE_SINGLE_CHANNEL_MPPT_CV:
      return mode_single_channel_mppt_cv_begin();
    case MODE_SINGLE_CHANNEL_MPP_CV:
      return mode_single_channel_mpp_cv_begin();
    case MODE_PI_TEST:
      return mode_pi_test_begin();
    case MODE_MANUAL_DUTY:
      return mode_manual_duty_begin();
    case MODE_SOLAR_FIVE:
      return mode_solar_five_begin();
    case MODE_AUTO:
      return mode_auto_begin();
    case MODE_MEASURE:
      return mode_measure_begin();
    case MODE_MEASURE_IV_SWEEP:
      return mode_measure_iv_sweep_begin();
    case MODE_SINGLE_CH_IV_SWEEP:
      return mode_single_ch_iv_sweep_begin();
    case MODE_SINGLE_CH_MPPT:
      return mode_single_ch_mppt_begin();
    case MODE_SINGLE_CH_5_MPPT:
      return mode_single_ch_5_mppt_begin();
    case MODE_DUAL_CH_MPPT:
      return mode_dual_ch_mppt_begin();
    case MODE_NONE:
      break;
  }

  return MODE_INIT_REFUSED;
}

mode_state_t mode_service(bool stop_request) {
  if (stop_request) stopping = true;

  switch (active_mode) {
    case MODE_EFFICIENCY:
      return mode_efficiency_service(stopping);
    case MODE_SINGLE_CHANNEL_MPPT_CV:
      return mode_single_channel_mppt_cv_service(stopping);
    case MODE_SINGLE_CHANNEL_MPP_CV:
      return mode_single_channel_mpp_cv_service(stopping);
    case MODE_PI_TEST:
      return mode_pi_test_service(stopping);
    case MODE_MANUAL_DUTY:
      return mode_manual_duty_service(stopping);
    case MODE_SOLAR_FIVE:
      return mode_solar_five_service(stopping);
    case MODE_AUTO:
      return mode_auto_service(stopping);
    case MODE_MEASURE:
      return mode_measure_service(stopping);
    case MODE_MEASURE_IV_SWEEP:
      return mode_measure_iv_sweep_service(stopping);
    case MODE_SINGLE_CH_IV_SWEEP:
      return mode_single_ch_iv_sweep_service(stopping);
    case MODE_SINGLE_CH_MPPT:
      return mode_single_ch_mppt_service(stopping);
    case MODE_SINGLE_CH_5_MPPT:
      return mode_single_ch_5_mppt_service(stopping);
    case MODE_DUAL_CH_MPPT:
      return mode_dual_ch_mppt_service(stopping);
    case MODE_NONE:
      break;
  }

  return MODE_STATE_EXIT;
}
