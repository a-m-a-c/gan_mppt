from pathlib import Path
p=Path('tools/tests/test_pi_test.py');s=p.read_text();pos=s.index('    def test_missing_end_still_turns_source_off_and_fails(self):')
s=s[:pos]+'''    def test_efficiency_capture_protocol(self):
        class EfficiencyLink(PiLink):
            def write(self, data):
                op = {0x14: 0x12, 0x15: 0x13}.get(data[0], data[0])
                super().write(bytes([op]) + data[1:])

            def read(self, size):
                packet = super().read(size)
                if not packet:
                    return packet
                n = measure.RECORD.size
                values = list(measure.RECORD.unpack(packet[:n]))
                values[9] = (values[9] & ~measure.PI_TEST) | measure.EFFICIENCY
                raw = measure.RECORD.pack(*values)
                return raw[:-2] + binascii.crc_hqx(raw[:-2], 0xFFFF).to_bytes(2, 'little') + packet[n:]

        instrument = Instrument()
        supply = SPS5162X(Mock(), instrument, instrument.identity, 8, 35)
        link = EfficiencyLink(instrument)
        sequence = TargetSequence([27], 1, efficiency=True)
        with tempfile.TemporaryDirectory() as directory, \\
                patch.object(measure.serial, 'Serial', return_value=link):
            result = script.runner.capture(supply, 'MOCK', [script.CurrentStep(0, 8)],
                output_dir=Path(directory), voltage_limit_v=30, final_hold_s=1,
                pre_seconds=.02, post_seconds=.01, make_plots=False,
                capture_command='efficiency', command_queue=sequence.queue,
                on_measurement_sample=sequence.sample, on_diagnostic=sequence.diagnostic,
                startup_ready=sequence.ready)
            self.assertTrue(result['complete'], result)
            self.assertTrue(result['output_off_confirmed'])
            self.assertTrue(link.end_seen)
            self.assertLess(result['pwm_stop_confirmed_s'], result['profile']['output_off_s'])
            self.assertEqual(sequence.acknowledged, 0)

'''+s[pos:];p.write_text(s)
p=Path('tools/README.md');s=p.read_text().replace('--fixed-vin 27 --warmup-seconds 300','--fixed-vin 27 --warmup-seconds 60');a=s.index('The PI-only mode holds a 27 V');b=s.index('The fixed-voltage test uses',a);s=s[:a]+'''The dedicated efficiency mode holds a 27 V input reference at 300 kHz, with P&O disabled.
It uses auto-mode INA228 averaging (1052 us conversions, 16 averages, 33.664 ms
per cycle) and records at 25 Hz. PI uses fresh averaged feedback, limiting duty
changes to one unit (0.1 percentage point) per 40 ms observation; at >=8.5 A it
backs off two units. Existing hard limits and hardware faults remain active.
Firmware timeout is 600 s. The script warms at 8 A for 60 s, then visits
76 levels from 8 to 0.5 A. Each 2.5 s hold reserves 1 s settling, 1 s averaging
and 0.5 s for VISA timing. Total source time is 250 s, plus baseline/shutdown.
'''+s[b:];s=s.replace('Debug/Release builds and eleven targeted tests pass, including the native\nPI-mode harness and mocked shutdown. Not flashed or power-tested by the agent.','The capture metadata identifies the averaged sensor configuration. Sensor-averaged\nsamples are retained in measure.csv; they are not unfiltered ADC observations.');p.write_text(s)
