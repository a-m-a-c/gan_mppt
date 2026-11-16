#ifndef MEASURE_IO_H
#define MEASURE_IO_H

#include <stdbool.h>
#include <stdint.h>

enum {
  MEASURE_VALID = 1U,
  MEASURE_SWITCHING = 2U,
  MEASURE_FAULT = 4U,
  MEASURE_END = 8U,
  MEASURE_RESTORE_FAILED = 16U,
  MEASURE_IV_SWEEP = 32U,
  // Non-IV capture uses bits 6/7 for startup gating; IV retains its existing meanings.
  MEASURE_START_GATED = 64U,
  MEASURE_START_ACCEPTED = 128U,
  MEASURE_PI_TEST = 2048U, // Non-IV mode identifier; overlaps IV_VOLTAGE only in IV mode.
  MEASURE_IV_DESCENDING = 64U,
  MEASURE_IV_COMPLETE = 128U,
  MEASURE_IV_VOLTAGE = 2048U, // Bits 8-10 remain the channel ID.
  MEASURE_MPPT_CV = 16384U, // Non-IV combined mode.
  MEASURE_CV_PHASE = 32768U, // Non-IV combined mode phase.
  MEASURE_MPP_CV = 8192U, // Non-IV CV test; overlaps IV_CURRENT_RAMP only in IV mode.
  MEASURE_EFFICIENCY = 4096U, // Non-IV mode identifier.
  MEASURE_IV_LIMITED = 4096U,
  MEASURE_IV_CURRENT_RAMP = 8192U,
  MEASURE_IV_DUTY_RAMP = 16384U,
  MEASURE_IV_RETURN_RAMP = 32768U,
};

typedef struct {
  uint32_t sequence;
  uint32_t time_us;
  uint32_t span_us;
  int32_t vin_mv;
  int32_t iin_ma;
  int32_t vout_mv;
  int32_t iout_ma;
  uint16_t duty;
  uint16_t flags;
  uint32_t dropped;
  uint32_t errors;
} measure_sample_t;

bool measure_io_begin(uint32_t channel);
bool measure_io_begin_efficiency(uint32_t channel);
struct mppt_status;
void measure_io_log_mppt(const struct mppt_status *status);
void measure_io_end(void);
void measure_io_set_flags(uint16_t flags);
void measure_io_service(void);
bool measure_io_owned(void);
bool measure_io_routes_i2c(void);
bool measure_io_ready(void);
bool measure_io_failed(void);
void measure_io_i2c_complete(void);
void measure_io_i2c_error(void);

#endif
