#include "command.h"

#include <stdbool.h>
#include <stdint.h>
#include "transport.h"
#include "main.h"
#include "serial.h"
#include "mode_manual_duty.h"
#include "mode_pi_test.h"
#include "mode_single_channel_mpp_cv.h"
#include "mode_single_channel_mppt_cv.h"
#include "mode_efficiency.h"
#include "mode_solar_five.h"

#define NUM_COMMAND_SLOTS 14

typedef enum {
  OP_SYSTEM_COMMAND_NONE = 0x00,
  OP_SYSTEM_COMMAND_RESET = 0x01,
  OP_SYSTEM_COMMAND_CLEAR_FAULT = 0x02,
  OP_SYSTEM_COMMAND_STOP = 0x03,
  OP_SYSTEM_COMMAND_RUN_SINGLE_CH_MPPT = 0x06,
  OP_SYSTEM_COMMAND_RUN_SINGLE_CH_IV_SWEEP = 0x07,
  OP_SYSTEM_COMMAND_BYPASS_ON = 0x08,
  OP_SYSTEM_COMMAND_BYPASS_OFF = 0x09,
  OP_SYSTEM_COMMAND_RUN_DUAL_CH_MPPT = 0x0A,
  OP_SYSTEM_COMMAND_RUN_SINGLE_CH_5_MPPT = 0x0B,
  OP_SYSTEM_COMMAND_RUN_AUTO = 0x0C,
  OP_SYSTEM_COMMAND_RUN_MEASURE = 0x0D,
  OP_SYSTEM_COMMAND_RUN_MEASURE_IV_SWEEP = 0x0E,
  OP_SYSTEM_COMMAND_RUN_MANUAL_DUTY = 0x0F,
  OP_MANUAL_DUTY_SET = 0x10,
  OP_SYSTEM_COMMAND_START_MEASURE = 0x11,
  OP_RUN_PI_TEST = 0x12,
  OP_PI_TEST_TARGET = 0x13,
  OP_RUN_EFFICIENCY = 0x14,
  OP_EFFICIENCY_TARGET = 0x15,
  OP_RUN_SOLAR_FIVE = 0x16,
  OP_RUN_SOLAR_SELECTED = 0x17,
  OP_RUN_MPP_CV = 0x18,
  OP_MPP_CV_TARGET = 0x19,
  OP_RUN_MPPT_CV = 0x1A,
  OP_MPPT_CV_TARGET = 0x1B
} serial_opcode_t;

static mode_t pending_mode;

static bool system_command_received_register[NUM_COMMAND_SLOTS];

static void accept_serial_command(transport_frame_t *frame) {
  switch (frame->op) {
    case OP_RUN_SOLAR_SELECTED:
      if (frame->len == 7U && !system_command_received_register[SYSTEM_COMMAND_STOP] &&
          mode_solar_five_configure_channels((uint16_t)frame->data[0] | ((uint16_t)frame->data[1] << 8),
            (uint16_t)frame->data[2] | ((uint16_t)frame->data[3] << 8),
            (uint16_t)frame->data[4] | ((uint16_t)frame->data[5] << 8), frame->data[6])) pending_mode = MODE_SOLAR_FIVE;
      break;
    case OP_RUN_SOLAR_FIVE:
      if (frame->len == 6U && !system_command_received_register[SYSTEM_COMMAND_STOP] &&
          mode_solar_five_configure((uint16_t)frame->data[0] | ((uint16_t)frame->data[1] << 8),
            (uint16_t)frame->data[2] | ((uint16_t)frame->data[3] << 8),
            (uint16_t)frame->data[4] | ((uint16_t)frame->data[5] << 8))) pending_mode = MODE_SOLAR_FIVE;
      break;
    case OP_RUN_EFFICIENCY:
      if (frame->len == 0U && !system_command_received_register[SYSTEM_COMMAND_STOP])
        pending_mode = MODE_EFFICIENCY;
      break;
    case OP_EFFICIENCY_TARGET:
      if (frame->len == 2U && !system_command_received_register[SYSTEM_COMMAND_STOP])
        (void)mode_efficiency_set_target((uint16_t)frame->data[0] | ((uint16_t)frame->data[1] << 8));
      break;
    case OP_RUN_MPPT_CV:
      if (frame->len == 0U && !system_command_received_register[SYSTEM_COMMAND_STOP])
        pending_mode = MODE_SINGLE_CHANNEL_MPPT_CV;
      break;
    case OP_MPPT_CV_TARGET:
      if (frame->len == 2U && !system_command_received_register[SYSTEM_COMMAND_STOP])
        (void)mode_single_channel_mppt_cv_set_target((uint16_t)frame->data[0] | ((uint16_t)frame->data[1] << 8));
      break;
    case OP_RUN_MPP_CV:
      if (frame->len == 0U && !system_command_received_register[SYSTEM_COMMAND_STOP])
        pending_mode = MODE_SINGLE_CHANNEL_MPP_CV;
      break;
    case OP_MPP_CV_TARGET:
      if (frame->len == 2U && !system_command_received_register[SYSTEM_COMMAND_STOP])
        (void)mode_single_channel_mpp_cv_set_target((uint16_t)frame->data[0] | ((uint16_t)frame->data[1] << 8));
      break;
    case OP_RUN_PI_TEST:
      if (frame->len == 0U && !system_command_received_register[SYSTEM_COMMAND_STOP])
        pending_mode = MODE_PI_TEST;
      break;
    case OP_PI_TEST_TARGET:
      if (frame->len == 2U && !system_command_received_register[SYSTEM_COMMAND_STOP])
        (void)mode_pi_test_set_target((uint16_t)frame->data[0] | ((uint16_t)frame->data[1] << 8));
      break;
    case OP_SYSTEM_COMMAND_START_MEASURE:
      if (frame->len == 0U && !system_command_received_register[SYSTEM_COMMAND_STOP])
        system_command_received_register[SYSTEM_COMMAND_START_MEASURE] = true;
      break;
    case OP_SYSTEM_COMMAND_RUN_MANUAL_DUTY:
      if (frame->len == 0U && !system_command_received_register[SYSTEM_COMMAND_STOP])
        pending_mode = MODE_MANUAL_DUTY;
      break;
    case OP_MANUAL_DUTY_SET:
      if (frame->len == 2U && !system_command_received_register[SYSTEM_COMMAND_STOP])
        (void)mode_manual_duty_set((uint16_t)frame->data[0] | ((uint16_t)frame->data[1] << 8));
      break;
    case OP_SYSTEM_COMMAND_RESET:
      system_command_received_register[SYSTEM_COMMAND_RESET] = true;
      break;
    case OP_SYSTEM_COMMAND_CLEAR_FAULT:
      system_command_received_register[SYSTEM_COMMAND_CLEAR_FAULT] = true;
      break;
    case OP_SYSTEM_COMMAND_STOP:
      system_command_received_register[SYSTEM_COMMAND_STOP] = true;
      pending_mode = MODE_NONE;
      break;
    case OP_SYSTEM_COMMAND_RUN_AUTO:
      system_command_received_register[SYSTEM_COMMAND_RUN_AUTO] = true;
      pending_mode = MODE_AUTO;
      break;
    case OP_SYSTEM_COMMAND_RUN_MEASURE:
      system_command_received_register[SYSTEM_COMMAND_RUN_MEASURE] = true;
      pending_mode = MODE_MEASURE;
      break;
    case OP_SYSTEM_COMMAND_RUN_MEASURE_IV_SWEEP:
      system_command_received_register[SYSTEM_COMMAND_RUN_MEASURE_IV_SWEEP] = true;
      pending_mode = MODE_MEASURE_IV_SWEEP;
      break;
    case OP_SYSTEM_COMMAND_RUN_SINGLE_CH_MPPT:
      system_command_received_register[SYSTEM_COMMAND_RUN_SINGLE_CH_MPPT] = true;
      pending_mode = MODE_SINGLE_CH_MPPT;
      break;
    case OP_SYSTEM_COMMAND_RUN_SINGLE_CH_IV_SWEEP:
      system_command_received_register[SYSTEM_COMMAND_RUN_SINGLE_CH_IV_SWEEP] = true;
      pending_mode = MODE_SINGLE_CH_IV_SWEEP;
      break;
    case OP_SYSTEM_COMMAND_RUN_SINGLE_CH_5_MPPT:
      system_command_received_register[SYSTEM_COMMAND_RUN_SINGLE_CH_5_MPPT] = true;
      pending_mode = MODE_SINGLE_CH_5_MPPT;
      break;
    case OP_SYSTEM_COMMAND_RUN_DUAL_CH_MPPT:
      system_command_received_register[SYSTEM_COMMAND_RUN_DUAL_CH_MPPT] = true;
      pending_mode = MODE_DUAL_CH_MPPT;
      break;
    case OP_SYSTEM_COMMAND_BYPASS_ON:
      system_command_received_register[SYSTEM_COMMAND_BYPASS_ON] = true;
      system_command_received_register[SYSTEM_COMMAND_BYPASS_OFF] = false;
      break;
    case OP_SYSTEM_COMMAND_BYPASS_OFF:
      system_command_received_register[SYSTEM_COMMAND_BYPASS_OFF] = true;
      system_command_received_register[SYSTEM_COMMAND_BYPASS_ON] = false;
      break;
    default:

      break;
  }
}

void command_init(void) {
  command_flush_all();
}

mode_t system_command_requested_mode(void) {
    return pending_mode;
}

bool system_command_received(system_commands_t command) {
    if (command >= NUM_COMMAND_SLOTS) return false;
    return system_command_received_register[command];
}

void command_service(void) {
  transport_frame_t frame;
  while (serial_take_next_frame(&frame)) {
    accept_serial_command(&frame);
  }
}

void command_flush_all(void) {
  pending_mode = MODE_NONE;
  for (int i = 0; i < NUM_COMMAND_SLOTS; i++) {
    system_command_received_register[i] = false;
  }
}
