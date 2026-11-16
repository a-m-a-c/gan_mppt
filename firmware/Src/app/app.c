#include <stdbool.h>
#include <stdint.h>

#include "app.h"

#include "channel.h"
#include "system.h"
#include "led.h"
#include "pwm.h"
#include "config.h"
#include "main.h"
#include "analog.h"
#include "check.h"
#include "status.h"
#include "channel_telem.h"
#include "mode.h"
#include "command.h"
#include "stream.h"
#include "serial.h"
#include "diode_bypass.h"
#include "mode_measure.h"
#include "mode_pi_test.h"
#include "mode_single_channel_mpp_cv.h"
#include "mode_single_channel_mppt_cv.h"
#include "mode_efficiency.h"
#include "mode_solar_five.h"
#include "mode_manual_duty.h"
#include "mode_measure_iv_sweep.h"
#include "measure_io.h"

volatile bool error_flag = false;

void app_setup(void) {
  channel_init_all();
  system_init();
  led_init();
  analog_init();
  telem_init(CHANNEL_A);
  telem_init(CHANNEL_B);
  telem_init(CHANNEL_C);
  telem_init(CHANNEL_D);
  telem_init(CHANNEL_E);
  telem_start_sweeps();
  pwm_init(CHANNEL_A);
  pwm_init(CHANNEL_B);
  pwm_init(CHANNEL_C);
  pwm_init(CHANNEL_D);
  pwm_init(CHANNEL_E);
  serial_init();
  command_init();
  stream_init();
}

static system_state_t prev_state = SYSTEM_STATE_INIT;

void app_loop(void) {
  if (pwm_faults_present()) {
    sys.state = SYSTEM_STATE_FAULTED;
  }

  serial_service();
  command_service();
  if (system_command_received(SYSTEM_COMMAND_BYPASS_ON)) enable_bypass(true);
  if (system_command_received(SYSTEM_COMMAND_BYPASS_OFF)) enable_bypass(false);
  if (system_command_received(SYSTEM_COMMAND_RESET)) sys.state = SYSTEM_STATE_RESET;

  const bool entered = (sys.state != prev_state);
  prev_state = sys.state;

  switch (sys.state) {
    /* -------------------- INIT STATE --------------------*/
    case SYSTEM_STATE_INIT: {
      sys.state = SYSTEM_STATE_CHECK;
      break;
    }

    /* -------------------- CHECK STATE --------------------*/
    case SYSTEM_STATE_CHECK: {
      if (entered) check_begin();

      check_result_t result = check_service();

      switch (result) {
        case CHECK_RUNNING:
          break;
        case CHECK_FAILED:
          sys.state = SYSTEM_STATE_FAULTED;
          break;
        case CHECK_PASSED:
          sys.state = SYSTEM_STATE_STANDBY;
          break;
      }
      break;
    }

    /* -------------------- STANDBY STATE --------------------*/
    case SYSTEM_STATE_STANDBY: {
      if (entered) pwm_stop_all();

      sys.mode = measure_io_owned() ? MODE_NONE : system_command_requested_mode();

      if (sys.mode != MODE_NONE) sys.state = SYSTEM_STATE_ACTIVE;
      break;
    }

    /* -------------------- ACTIVE STATE --------------------*/
    case SYSTEM_STATE_ACTIVE: {
      if (entered) {
        mode_request_result_t init_result = mode_begin(sys.mode);
        switch (init_result) {
          case MODE_INIT_FAULT:
            sys.state = SYSTEM_STATE_FAULTED;
            break;
          case MODE_INIT_REFUSED:
            sys.mode = MODE_NONE;
            sys.state = SYSTEM_STATE_STANDBY;
            break;
          case MODE_INIT_OK:
            break;
        }
      }
      if (sys.state != SYSTEM_STATE_ACTIVE) break;

      const bool stop_request = system_command_received(SYSTEM_COMMAND_STOP);
      mode_state_t state = mode_service(stop_request);

      switch (state) {
        case MODE_STATE_RUNNING:
          break;
        case MODE_STATE_FAULTED:
          sys.state = SYSTEM_STATE_FAULTED;
          break;
        case MODE_STATE_EXIT:
          sys.mode = MODE_NONE;
          sys.state = SYSTEM_STATE_STANDBY;
          break;
      }
      break;
    }

    /* -------------------- FAULTED STATE --------------------*/
    case SYSTEM_STATE_FAULTED: {
      if (entered) pwm_stop_all();

      if (system_command_received(SYSTEM_COMMAND_CLEAR_FAULT) && pwm_clear_faults()) {
        sys.state = SYSTEM_STATE_CHECK;
      }
      break;
    }

    /* -------------------- RESET STATE --------------------*/
    case SYSTEM_STATE_RESET: {
      if (entered) {
        pwm_stop_all();
        HAL_NVIC_SystemReset();
      }
      error_flag = true;
      break;
    }
  }

  if (sys.mode == MODE_MANUAL_DUTY && sys.state != SYSTEM_STATE_ACTIVE) {
    mode_manual_duty_end();
    sys.mode = MODE_NONE;
  }
  if (sys.mode == MODE_SOLAR_FIVE && sys.state != SYSTEM_STATE_ACTIVE) mode_solar_five_end();
  analog_service();
  status_service();
  if (measure_io_owned()) {
    if (sys.state != SYSTEM_STATE_ACTIVE ||
        (sys.mode != MODE_MEASURE && sys.mode != MODE_MEASURE_IV_SWEEP &&
         sys.mode != MODE_PI_TEST && sys.mode != MODE_EFFICIENCY &&
         sys.mode != MODE_SINGLE_CHANNEL_MPP_CV && sys.mode != MODE_SINGLE_CHANNEL_MPPT_CV)) {
      if (sys.mode == MODE_SINGLE_CHANNEL_MPPT_CV) mode_single_channel_mppt_cv_end();
      else if (sys.mode == MODE_SINGLE_CHANNEL_MPP_CV) mode_single_channel_mpp_cv_end();
      else if (sys.mode == MODE_EFFICIENCY) mode_efficiency_end();
      else if (sys.mode == MODE_PI_TEST) mode_pi_test_end();
      else if (sys.mode == MODE_MEASURE_IV_SWEEP) mode_measure_iv_sweep_end();
      else mode_measure_end();
    }
    measure_io_service();
  } else {
    stream_service();
    telem_service();
  }
  command_flush_all();
}
