from pathlib import Path

def edit(p,a,b):
 p=Path(p);s=p.read_text(encoding='utf-8-sig');assert a in s,(p,a);p.write_text(s.replace(a,b),encoding='utf-8')
edit('firmware/Inc/app/modes/mode.h','  MODE_EFFICIENCY\n','  MODE_EFFICIENCY,\n  MODE_SOLAR_FIVE\n')
edit('firmware/CMakeLists.txt','    Src/app/modes/mode_efficiency.c','    Src/app/modes/mode_efficiency.c\n    Src/app/modes/mode_solar_five.c')
edit('firmware/Src/app/modes/mode.c','#include "mode_auto.h"','#include "mode_auto.h"\n#include "mode_solar_five.h"')
edit('firmware/Src/app/modes/mode.c','    case MODE_AUTO:\n      return mode_auto_begin();','    case MODE_SOLAR_FIVE:\n      return mode_solar_five_begin();\n    case MODE_AUTO:\n      return mode_auto_begin();')
edit('firmware/Src/app/modes/mode.c','    case MODE_AUTO:\n      return mode_auto_service(stopping);','    case MODE_SOLAR_FIVE:\n      return mode_solar_five_service(stopping);\n    case MODE_AUTO:\n      return mode_auto_service(stopping);')
edit('firmware/Src/app/command.c','#include "mode_efficiency.h"','#include "mode_efficiency.h"\n#include "mode_solar_five.h"')
edit('firmware/Src/app/command.c','  OP_EFFICIENCY_TARGET = 0x15','  OP_EFFICIENCY_TARGET = 0x15,\n  OP_RUN_SOLAR_FIVE = 0x16')
edit('firmware/Src/app/command.c','    case OP_RUN_EFFICIENCY:','''    case OP_RUN_SOLAR_FIVE:
      if (frame->len == 6U && !system_command_received_register[SYSTEM_COMMAND_STOP] &&
          mode_solar_five_configure((uint16_t)frame->data[0] | ((uint16_t)frame->data[1] << 8),
            (uint16_t)frame->data[2] | ((uint16_t)frame->data[3] << 8),
            (uint16_t)frame->data[4] | ((uint16_t)frame->data[5] << 8))) pending_mode = MODE_SOLAR_FIVE;
      break;
    case OP_RUN_EFFICIENCY:''')
edit('firmware/Src/app/app.c','#include "mode_efficiency.h"','#include "mode_efficiency.h"\n#include "mode_solar_five.h"')
edit('firmware/Src/app/app.c','  analog_service();','  if (sys.mode == MODE_SOLAR_FIVE && sys.state != SYSTEM_STATE_ACTIVE) mode_solar_five_end();\n  analog_service();')
edit('firmware/Src/app/stream.c','#include "mode_manual_duty.h"','#include "mode_manual_duty.h"\n#include "mode_solar_five.h"')
edit('firmware/Src/app/stream.c','#define STREAM_PACKET_COUNT 28U','#define STREAM_PACKET_COUNT 29U')
edit('firmware/Src/app/stream.c','static uint32_t vbus_mv;','static uint32_t vbus_mv;\nstatic uint64_t solar_status;')
edit('firmware/Src/app/stream.c','  if (index == 27U) {','  if (index == 28U) {\n    uint8_t status[8];\n    put_u32(status, (uint32_t)solar_status);\n    put_u32(status + 4, (uint32_t)(solar_status >> 32));\n    return serial_send(0xB2U, status, 8U);\n  }\n  if (index == 27U) {')
edit('firmware/Src/app/stream.c','    vbus_mv = sys.vbus_mv;','    vbus_mv = sys.vbus_mv;\n    solar_status = mode_solar_five_status();')
edit('tools/console.py','    "efficiency_target": 0x15,','    "efficiency_target": 0x15,\n    "solar_five": 0x16,')
edit('tools/console.py','0xB1: ("manual_duty_fault", 8, False)}','0xB1: ("manual_duty_fault", 8, False),\n                 0xB2: ("solar_status", 8, False)}')
edit('tools/console.py','if name in ("manual_duty_target", "manual_duty_fault"):','if name in ("manual_duty_target", "manual_duty_fault", "solar_status"):')
for file in ['manual_duty_harness.c','measure_startup_harness.c']:
 edit('tools/tests/'+file,'bool mode_efficiency_set_target(uint16_t mv)', 'bool mode_solar_five_configure(uint16_t v, uint16_t s, uint16_t r) { (void)v; (void)s; (void)r; return true; }\nbool mode_efficiency_set_target(uint16_t mv)')
