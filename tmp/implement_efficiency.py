from pathlib import Path

def edit(path,old,new):
 p=Path(path);s=p.read_text();assert old in s,(path,old);p.write_text(s.replace(old,new))
p=Path('firmware/Src/app/modes/mode_pi_test.c');s=p.read_text().replace('mode_pi_test','mode_efficiency').replace('PI_TEST','EFFICIENCY')
s=s.replace('#define EFFICIENCY_PERIOD_MS 1U // 1000 Hz control; current-source startup needs fast feedback.','#define EFFICIENCY_PERIOD_MS 40U // 25 Hz; sensor averaging takes 33.664 ms.')
s=s.replace('measure_io_begin(CHANNEL_A)','measure_io_begin_efficiency(CHANNEL_A)').replace('now - ch->telem.tick_ms > 10U','now - ch->telem.tick_ms > 120U')
s=s.replace('      if (ch->telem.iin_a >= EFFICIENCY_CURRENT_BACKOFF_A) {','''      // At most 0.1 percentage point per fresh 40 ms sample; avoid outrunning averaged feedback.
      uint16_t applied = ch->pwm.duty_applied;
      if (requested_duty > applied + 1U) {
        requested_duty = applied + 1U;
        pi_track(&pi, requested_duty);
      } else if (applied > requested_duty + 1U) {
        requested_duty = applied - 1U;
        pi_track(&pi, requested_duty);
      }
      if (ch->telem.iin_a >= EFFICIENCY_CURRENT_BACKOFF_A) {''').replace('Back off 2 units per fresh ms','Back off 2 units per fresh sample')
Path('firmware/Src/app/modes/mode_efficiency.c').write_text(s)
Path('firmware/Inc/app/modes/mode_efficiency.h').write_text(Path('firmware/Inc/app/modes/mode_pi_test.h').read_text().replace('PI_TEST','EFFICIENCY').replace('mode_pi_test','mode_efficiency'))
edit('firmware/Inc/app/modes/mode.h','  MODE_PI_TEST\n','  MODE_PI_TEST,\n  MODE_EFFICIENCY\n')
edit('firmware/Src/app/modes/mode.c','#include "mode_pi_test.h"','#include "mode_pi_test.h"\n#include "mode_efficiency.h"')
edit('firmware/Src/app/modes/mode.c','    case MODE_PI_TEST:\n      return mode_pi_test_begin();','    case MODE_EFFICIENCY:\n      return mode_efficiency_begin();\n    case MODE_PI_TEST:\n      return mode_pi_test_begin();')
edit('firmware/Src/app/modes/mode.c','    case MODE_PI_TEST:\n      return mode_pi_test_service(stopping);','    case MODE_EFFICIENCY:\n      return mode_efficiency_service(stopping);\n    case MODE_PI_TEST:\n      return mode_pi_test_service(stopping);')
edit('firmware/CMakeLists.txt','    Src/app/modes/mode_pi_test.c','    Src/app/modes/mode_pi_test.c\n    Src/app/modes/mode_efficiency.c')
edit('firmware/Src/app/command.c','#include "mode_pi_test.h"','#include "mode_pi_test.h"\n#include "mode_efficiency.h"')
edit('firmware/Src/app/command.c','  OP_PI_TEST_TARGET = 0x13','  OP_PI_TEST_TARGET = 0x13,\n  OP_RUN_EFFICIENCY = 0x14,\n  OP_EFFICIENCY_TARGET = 0x15')
edit('firmware/Src/app/command.c','    case OP_RUN_PI_TEST:','''    case OP_RUN_EFFICIENCY:
      if (frame->len == 0U && !system_command_received_register[SYSTEM_COMMAND_STOP])
        pending_mode = MODE_EFFICIENCY;
      break;
    case OP_EFFICIENCY_TARGET:
      if (frame->len == 2U && !system_command_received_register[SYSTEM_COMMAND_STOP])
        (void)mode_efficiency_set_target((uint16_t)frame->data[0] | ((uint16_t)frame->data[1] << 8));
      break;
    case OP_RUN_PI_TEST:''')
edit('firmware/Inc/drivers/measure_io.h','  MEASURE_IV_LIMITED = 4096U,','  MEASURE_EFFICIENCY = 4096U, // Non-IV mode identifier.\n  MEASURE_IV_LIMITED = 4096U,')
edit('firmware/Inc/drivers/measure_io.h','bool measure_io_begin(uint32_t channel);','bool measure_io_begin(uint32_t channel);\nbool measure_io_begin_efficiency(uint32_t channel);')
edit('firmware/Src/drivers/measure_io.c','#define ADC_FAST 0xB000U','#define ADC_FAST 0xB000U\n#define ADC_EFFICIENCY 0xBB6AU // 2 * 1052 us * 16 averages = 33.664 ms.\nstatic uint16_t adc_config;\nstatic uint32_t sample_period_us, settle_ms, stale_ms;')
edit('firmware/Src/drivers/measure_io.c','  channel = selected_channel;','  adc_config = ADC_FAST;\n  sample_period_us = SAMPLE_PERIOD_US;\n  settle_ms = 1U;\n  stale_ms = STALE_TIMEOUT_MS;\n  channel = selected_channel;')
edit('firmware/Src/drivers/measure_io.c','void measure_io_end(void) { closing = true; }','''bool measure_io_begin_efficiency(uint32_t selected_channel) {
  if (!measure_io_begin(selected_channel)) return false;
  adc_config = ADC_EFFICIENCY;
  sample_period_us = 40000U; // 25 Hz, longer than the 33.664 ms conversion cycle.
  settle_ms = 40U;
  stale_ms = 120U; // Three missing 40 ms observations.
  return true;
}

void measure_io_end(void) { closing = true; }''')
edit('firmware/Src/drivers/measure_io.c','true, ADC_FAST, 2U','true, adc_config, 2U')
edit('firmware/Src/drivers/measure_io.c','reg16() != ADC_FAST','reg16() != adc_config')
edit('firmware/Src/drivers/measure_io.c','now - phase_ms < 1U','now - phase_ms < settle_ms')
edit('firmware/Src/drivers/measure_io.c','now_us - SAMPLE_PERIOD_US','now_us - sample_period_us')
edit('firmware/Src/drivers/measure_io.c','now - last_sample_ms > STALE_TIMEOUT_MS','now - last_sample_ms > stale_ms')
edit('firmware/Src/drivers/measure_io.c','< SAMPLE_PERIOD_US','< sample_period_us')
edit('tools/console.py','    "pi_target": 0x13,','    "pi_target": 0x13,\n    "efficiency": 0x14,\n    "efficiency_target": 0x15,')
edit('tools/measure.py','PI_TEST = 2048','PI_TEST = 2048\nEFFICIENCY = 4096')
edit('tools/measure.py','command in ("measure", "pi_test")','command in ("measure", "pi_test", "efficiency")')
edit('tools/measure_pi_response.py','def __init__(self, targets: list[float], hold: float):','def __init__(self, targets: list[float], hold: float, *, efficiency: bool = False):\n        self.mode_flag = measure.EFFICIENCY if efficiency else measure.PI_TEST\n        self.target_command = "efficiency_target" if efficiency else "pi_target"')
edit('tools/measure_pi_response.py','row["flags"] & measure.PI_TEST','row["flags"] & self.mode_flag')
edit('tools/measure_pi_response.py','console.OPCODES["pi_target"]','console.OPCODES[self.target_command]')
edit('tools/measure_mppt_profile.py','capture_command not in ("measure", "pi_test")','capture_command not in ("measure", "pi_test", "efficiency")')
edit('tools/measure_mppt_profile.py','    suffix = "measure_pi_response" if capture_command == "pi_test" else "measure_mppt_profile"','    suffix = {"efficiency": "measure_efficiency", "pi_test": "measure_pi_response",\n              "measure": "measure_mppt_profile"}[capture_command]')
edit('tools/measure_mppt_profile.py','or bool(row["flags"] & measure.PI_TEST) != (capture_command == "pi_test"))','or (row["flags"] & (measure.PI_TEST | measure.EFFICIENCY)) !=\n                           {"measure": 0, "pi_test": measure.PI_TEST, "efficiency": measure.EFFICIENCY}[capture_command])')
edit('tools/measure_mppt_profile.py','on_complete=stop_before_source_off if capture_command == "pi_test" else None','on_complete=stop_before_source_off if capture_command in ("pi_test", "efficiency") else None')
edit('tools/measure_mppt_profile.py','if capture_command != "pi_test":','if capture_command not in ("pi_test", "efficiency"):')
edit('tools/measure_efficiency.py','TargetSequence([a.fixed_vin],1)','TargetSequence([a.fixed_vin],1,efficiency=True)')
edit('tools/measure_efficiency.py','capture_command="pi_test"','capture_command="efficiency"')
edit('tools/measure_efficiency.py','print(f"PI-only {a.fixed_vin:g} V','print(f"Efficiency mode (25 Hz, sensor averaged), {a.fixed_vin:g} V')
edit('tools/measure_efficiency.py','fixed_vin_v=a.fixed_vin,step_a=','sensor_adc_config="0xBB6A" if a.fixed_vin is not None else "0xB000",\n                sample_period_ms=40 if a.fixed_vin is not None else None,\n                fixed_vin_v=a.fixed_vin,step_a=')
edit('tools/tests/test_measure_efficiency.py',"kw['capture_command'],'pi_test'","kw['capture_command'],'efficiency'")
edit('tools/tests/test_measure_efficiency.py','flags=measure.PI_TEST','flags=measure.EFFICIENCY')
