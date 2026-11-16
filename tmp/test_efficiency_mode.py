from pathlib import Path
for file in ['manual_duty_harness.c','measure_startup_harness.c']:
 p=Path('tools/tests')/file;s=p.read_text();s=s.replace('bool mode_pi_test_set_target(uint16_t mv)', 'bool mode_efficiency_set_target(uint16_t mv) { (void)mv; return false; }\nbool mode_pi_test_set_target(uint16_t mv)');p.write_text(s)
p=Path('tools/tests/pi_test_harness.c');s=p.read_text().replace('mode_pi_test','mode_efficiency').replace('MEASURE_PI_TEST','MEASURE_EFFICIENCY').replace('bool measure_io_begin(', 'bool measure_io_begin_efficiency(').replace('now++; channel_a.telem.tick_ms', 'now += 40; channel_a.telem.tick_ms').replace('now += 11;', 'now += 121;')
s=s.replace('for (int i=0; i<10; i++) step(40, 26);','''for (int i=0; i<10; i++) {
    uint16_t before = channel_a.pwm.duty_applied;
    step(40, 26);
    assert(channel_a.pwm.duty_applied <= before + 1U);
    // Repeated servicing of the same sensor observation must not ramp further.
    for (int j=0; j<5; j++) { now++; assert(mode_efficiency_service(false) == MODE_STATE_RUNNING); }
    assert(channel_a.pwm.duty_applied <= before + 1U);
  }''')
Path('tools/tests/efficiency_harness.c').write_text(s)
p=Path('tools/tests/test_pi_test.py');s=p.read_text();a=s.index('    def test_firmware(self):');b=s.index('    def sample(',a);method=s[a:b].replace('test_firmware','test_efficiency_firmware').replace('pi_test_harness','efficiency_harness').replace('mode_pi_test.c','mode_efficiency.c');s=s[:b]+method+s[b:];p.write_text(s)
p=Path('tools/tests/measure_io_harness.c');s=p.read_text();s=s.replace('int main(void) {','''int main(void) {
  setup(); measure_io_end(); finish();
  sample_packets = final_packets = 0U;
  restart_count = stream_count = 0U;
  assert(measure_io_begin_efficiency(0));
  measure_io_set_flags(MEASURE_EFFICIENCY | MEASURE_START_GATED);
  until_ready();
  assert(registers[0][1] == 0xBB6AU && registers[1][1] == 0xBB6AU);
  for (unsigned i = 0; i < 4000; i++) pump();
  assert(sample_packets >= 10U && sample_packets <= 11U);
  assert(!measure_io_failed());
  measure_io_end(); finish();
  assert(final_flags == (MEASURE_END | MEASURE_EFFICIENCY | MEASURE_START_GATED));
''');p.write_text(s)
p=Path('tools/tests/test_measure_efficiency.py');s=p.read_text().replace("steps[1].time_s,300","steps[1].time_s,60").replace("kw['final_hold_s'],490","kw['final_hold_s'],250");s=s.replace("'--warmup-seconds','300']\n            with patch.object(sys,'argv',args),patch.object(efficiency.SPS5162X,'open'),", "'--warmup-seconds','60']\n            with patch.object(sys,'argv',args),patch.object(efficiency.SPS5162X,'open'),");p.write_text(s)
