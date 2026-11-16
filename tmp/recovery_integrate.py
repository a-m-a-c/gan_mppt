from pathlib import Path

def edit(p,a,b):
 p=Path(p);s=p.read_text(encoding='utf-8-sig');assert a in s,(str(p),a);p.write_text(s.replace(a,b))
edit('firmware/Inc/app/modes/mode_auto.h','#include "mode.h"','#include "mode.h"\n#include <stdint.h>')
edit('firmware/Inc/app/modes/mode_auto.h','mode_request_result_t mode_auto_begin(void);','mode_request_result_t mode_auto_begin(void);\nmode_request_result_t mode_auto_begin_channels(uint8_t mask);')
edit('firmware/Src/app/modes/mode_auto.c','static control_phase_t current_phase;','static control_phase_t current_phase;\nstatic uint8_t channel_mask = 31U;')
edit('firmware/Src/app/modes/mode_auto.c','  switch (auto_chan->state) {','  if (!(channel_mask & (1U << chan->id))) return;\n  switch (auto_chan->state) {')
edit('firmware/Src/app/modes/mode_auto.c','  if (auto_chan->state != AUTO_CHANNEL_ON','  if (!(channel_mask & (1U << chan->id))) return;\n  if (auto_chan->state != AUTO_CHANNEL_ON')
edit('firmware/Src/app/modes/mode_auto.c','mode_request_result_t mode_auto_begin(void) {\n  control_init(&control_cfg);','''mode_request_result_t mode_auto_begin(void) {
  return mode_auto_begin_channels(31U);
}

mode_request_result_t mode_auto_begin_channels(uint8_t mask) {
  if (!mask || (mask & ~31U)) return MODE_INIT_REFUSED;
  channel_mask = mask;
  control_cfg.channel_a_enabled = (mask & 1U) != 0U;
  control_cfg.channel_b_enabled = (mask & 2U) != 0U;
  control_cfg.channel_c_enabled = (mask & 4U) != 0U;
  control_cfg.channel_d_enabled = (mask & 8U) != 0U;
  control_cfg.channel_e_enabled = (mask & 16U) != 0U;
  control_init(&control_cfg);''')
edit('firmware/Inc/app/modes/mode_solar_five.h','mode_request_result_t mode_solar_five_begin(void);','bool mode_solar_five_configure_channels(uint16_t min_mv, uint16_t sweep_s, uint16_t run_s, uint8_t mask);\nmode_request_result_t mode_solar_five_begin(void);')
edit('firmware/Src/app/modes/mode_solar_five.c','static uint8_t done_mask, limited_mask;','static uint8_t done_mask, limited_mask;\nstatic uint8_t selected_mask = 31U;')
edit('firmware/Src/app/modes/mode_solar_five.c','bool mode_solar_five_configure(uint16_t min_mv, uint16_t sweep_s, uint16_t run_s) {','''bool mode_solar_five_configure(uint16_t min_mv, uint16_t sweep_s, uint16_t run_s) {
  return mode_solar_five_configure_channels(min_mv, sweep_s, run_s, 31U);
}

bool mode_solar_five_configure_channels(uint16_t min_mv, uint16_t sweep_s, uint16_t run_s, uint8_t mask) {
  if (!mask || (mask & ~31U)) return false;''')
edit('firmware/Src/app/modes/mode_solar_five.c','  minimum_mv = min_mv;','  selected_mask = mask;\n  minimum_mv = min_mv;')
edit('firmware/Src/app/modes/mode_solar_five.c','    const chan_telem_t *t = &channel_by_id(i)->telem;','    if (!(selected_mask & (1U << i))) continue;\n    const chan_telem_t *t = &channel_by_id(i)->telem;')
edit('firmware/Src/app/modes/mode_solar_five.c','      const channel_t *ch = channel_by_id(i);','      if (!(selected_mask & (1U << i))) continue;\n      const channel_t *ch = channel_by_id(i);')
edit('firmware/Src/app/modes/mode_solar_five.c','      if (done_mask & bit) continue;','      if (!(selected_mask & bit) || (done_mask & bit)) continue;')
edit('firmware/Src/app/modes/mode_solar_five.c','if (mode_auto_begin() != MODE_INIT_OK)','if (mode_auto_begin_channels(selected_mask) != MODE_INIT_OK)')
edit('firmware/Src/app/command.c','  OP_RUN_SOLAR_FIVE = 0x16','  OP_RUN_SOLAR_FIVE = 0x16,\n  OP_RUN_SOLAR_SELECTED = 0x17')
edit('firmware/Src/app/command.c','    case OP_RUN_SOLAR_FIVE:','''    case OP_RUN_SOLAR_SELECTED:
      if (frame->len == 7U && !system_command_received_register[SYSTEM_COMMAND_STOP] &&
          mode_solar_five_configure_channels((uint16_t)frame->data[0] | ((uint16_t)frame->data[1] << 8),
            (uint16_t)frame->data[2] | ((uint16_t)frame->data[3] << 8),
            (uint16_t)frame->data[4] | ((uint16_t)frame->data[5] << 8), frame->data[6])) pending_mode = MODE_SOLAR_FIVE;
      break;
    case OP_RUN_SOLAR_FIVE:''')
edit('tools/console.py','    "solar_five": 0x16,','    "solar_five": 0x16,\n    "solar_selected": 0x17,')
edit('tools/measure_solar_five.py','def capture(port, folder, min_v, sweep_s, run_s):','def capture(port, folder, min_v, sweep_s, run_s, *, channel_mask=31, on_row=None):')
edit('tools/measure_solar_five.py','    folder = Path(folder)\n    folder.mkdir','    if not 1 <= channel_mask <= 31: raise ValueError("Invalid channel mask")\n    if channel_mask != 31: payload += bytes([channel_mask])\n    folder = Path(folder)\n    folder.mkdir')
edit('tools/measure_solar_five.py',"                   shutdown_confirmed=False)","                   shutdown_confirmed=False,channel_mask=channel_mask)")
edit('tools/measure_solar_five.py','    rows = 0\n','    rows = 0\n    requested_stop = False\n')
edit('tools/measure_solar_five.py','nonlocal pending, latest_status, rows, terminal, acknowledged, last_phase','nonlocal pending, latest_status, rows, terminal, acknowledged, last_phase, requested_stop')
edit('tools/measure_solar_five.py',"                            writer.writerow(row);rows+=1","""                            writer.writerow(row);rows+=1
                            if row['running_mask'] & ~channel_mask:
                                raise RuntimeError('Unexpected channel running outside selected mask')
                            if on_row is not None and phase < 5 and not requested_stop and on_row(row):
                                requested_stop=True
                                link.write(console.encode(console.OPCODES['stop']))""")
edit('tools/measure_solar_five.py',"console.OPCODES['solar_five'],payload","console.OPCODES['solar_five' if channel_mask == 31 else 'solar_selected'],payload")
edit('tools/measure_solar_five.py',"                    summary['complete'] = terminal == 5\n                    if terminal != 5: summary['error'] = f'Firmware ended in {PHASES[terminal]}'","                    summary['complete'] = (terminal == 7 and requested_stop) if on_row is not None else terminal == 5\n                    if not summary['complete']: summary['error'] = f'Firmware ended in {PHASES[terminal]}'")
for file in ['manual_duty_harness.c','measure_startup_harness.c']:
 edit('tools/tests/'+file,'bool mode_solar_five_configure(uint16_t v, uint16_t s, uint16_t r)', 'bool mode_solar_five_configure_channels(uint16_t v, uint16_t s, uint16_t r, uint8_t m) { (void)v; (void)s; (void)r; (void)m; return true; }\nbool mode_solar_five_configure(uint16_t v, uint16_t s, uint16_t r)')
edit('tools/tests/solar_five_harness.c','mode_request_result_t mode_auto_begin(void) { auto_started++;return MODE_INIT_OK; }','mode_request_result_t mode_auto_begin_channels(uint8_t mask) { assert(mask==1 || mask==31);auto_started++;return MODE_INIT_OK; }')
