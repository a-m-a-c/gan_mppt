import csv
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import console
import measure_solar_tracking as tracking


class TrackingTests(unittest.TestCase):
    def test_completion_and_interrupt_stop(self):
        class Link:
            in_waiting = 1
            def __init__(self, interrupt):
                self.interrupt = interrupt
                self.commands = []
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def write(self, data): self.commands.append(data[0])
            def flush(self): pass
            def reset_input_buffer(self): pass
            def read(self, n):
                if self.interrupt: raise KeyboardInterrupt
                time.sleep(.01)
                result = b''
                for ident, (name, size, signed) in console.STREAM.items():
                    value = 27000 if 'vin' in name else 1000
                    result += bytes([ident, size])+value.to_bytes(size, 'little', signed=signed)
                return result
        for interrupt in [False, True]:
            with tempfile.TemporaryDirectory() as d:
                link = Link(interrupt)
                with patch.object(tracking.serial, 'Serial', return_value=link):
                    result = tracking.capture('MOCK', Path(d)/'capture', .04)
                self.assertEqual(result['complete'], not interrupt)
                self.assertTrue(result['stop_command_sent'])
                self.assertFalse(result['shutdown_confirmed'])
                self.assertEqual(link.commands, [console.OPCODES[x] for x in ['stop', 'auto', 'stop']])

    def test_energy_and_plots(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder/'run.json').write_text(json.dumps(dict(complete=True)))
            with (folder/'telemetry.csv').open('w', newline='') as f:
                writer = csv.DictWriter(f, ['host_s', *console.STREAM_NAMES])
                writer.writeheader()
                for k in range(101):
                    row = dict.fromkeys(console.STREAM_NAMES, 0)
                    for vin, iin, _, _, _ in console.CHANNEL_FIELDS.values():
                        row.update({vin: 20000, iin: 1000})
                    writer.writerow(dict(host_s=k/10, **row))
            report = tracking.plot(folder)
            self.assertAlmostEqual(report['total_input_wh'], 100*10/3600)
            self.assertTrue((folder/'solar_tracking.png').exists())
            self.assertTrue((folder/'solar_energy.png').exists())
            self.assertFalse(list(folder.glob('*.svg')))


if __name__ == '__main__': unittest.main()
