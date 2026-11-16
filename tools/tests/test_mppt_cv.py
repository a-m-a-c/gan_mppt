from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class CvFirmwareTests(unittest.TestCase):
    def test_combined_controller(self):
        compiler = shutil.which("gcc")
        if not compiler:
            self.skipTest("Host GCC unavailable")
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            (temp / "main.h").write_text('#include <stdint.h>\nuint32_t HAL_GetTick(void);\n')
            binary = temp / "measure_startup.exe"
            args = [compiler, "-std=c11", "-Wall", "-Wextra", "-Werror"]
            for include in [temp, *(root / "firmware" / p for p in [
                "Inc", "Inc/app", "Inc/app/modes", "Inc/drivers", "Inc/app/control",
                "Inc/app/control/controllers", "Inc/app/control/control_helpers"])]:
                args += ["-I", str(include)]
            args += [str(root / p) for p in ["tools/tests/mppt_cv_harness.c",
                     "firmware/Src/app/modes/mode_single_channel_mppt_cv.c", "firmware/Src/app/control/control_helpers/pi.c", "firmware/Src/app/control/control_helpers/perturb_observe.c"]]
            args += ["-lm", "-o", str(binary)]
            result = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Combined MPPT CV checks passed", result.stdout)


class CombinedHostTests(unittest.TestCase):
    def test_reference_handshake(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        import measure_mppt_cv as cv
        import measure
        reference = cv.CvReference(48)
        row = dict(end=False, fault=False, channel="A", flags=measure.MPPT_CV,
                   valid=True, switching=False, t_host_s=0)
        reference.sample(row)
        self.assertEqual(reference.queue.get_nowait(), bytes([0x1B, 2, 0x80, 0xbb, 0xcc]))
        self.assertFalse(reference.ready.is_set())
        reference.diagnostic(dict(channel="A", updated=True, target_mv=48000))
        self.assertTrue(reference.ready.is_set())
        row.update(flags=measure.MPPT_CV | measure.START_ACCEPTED, t_host_s=1)
        reference.sample(row)
        row.update(t_host_s=32)
        with self.assertRaises(TimeoutError): reference.sample(row)
        for target in (0, 50.4, float("nan")):
            with self.assertRaises(ValueError): cv.CvReference(target)

    def test_current_or_time_completion(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        import measure_mppt_cv as cv
        import measure
        r = cv.CvReference(45.5, 1200, .5)
        r.ready.set()
        row = dict(end=False, fault=False, channel="A", flags=measure.MPPT_CV,
                   valid=True, switching=True, t_host_s=0, t_s=0, iout_ma=100, sequence_gap=0)
        for i in range(1100):
            row.update(t_s=i/1000,t_host_s=i/1000); r.sample(row)
        self.assertFalse(r.finish.is_set())  # Low current before CV is not completion.
        row['flags'] |= measure.CV_PHASE
        for i in range(1100,1900):
            row.update(t_s=i/1000,t_host_s=i/1000); r.sample(row)
        row.update(t_s=1.9,t_host_s=1.9,iout_ma=500); r.sample(row)
        self.assertFalse(r.finish.is_set())  # Exactly500 mA resets the dwell.
        row['iout_ma'] = 490
        for i in range(1901,2700):
            row.update(t_s=i/1000,t_host_s=i/1000); r.sample(row)
        row.update(t_s=2.701,t_host_s=2.701,sequence_gap=1);r.sample(row)
        self.assertFalse(r.finish.is_set())
        row['sequence_gap'] = 0
        for i in range(2702,3703):
            row.update(t_s=i/1000,t_host_s=i/1000);r.sample(row)
        self.assertTrue(r.finish.is_set())
        self.assertEqual(r.finish_reason,"output_current_below_threshold")
        r = cv.CvReference(45.5,1200,.5);r.ready.set()
        row.update(t_s=0,t_host_s=0,iout_ma=2000);r.sample(row)
        row.update(t_s=1199.999,t_host_s=1199.999);r.sample(row)
        self.assertFalse(r.finish.is_set())
        row.update(t_s=1200,t_host_s=1200);r.sample(row)
        self.assertEqual(r.finish_reason,"post_cv_time_limit")

    def test_serial_capture_and_stop(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from unittest.mock import patch, Mock
        from contextlib import nullcontext
        from sps5162x import SPS5162X
        import binascii
        import json
        import measure_mppt_cv as cv
        import measure
        from test_pi_test import PiLink
        from test_sps5162x import Instrument

        class CvLink(PiLink):
            def write(self, data):
                op = {0x1A: 0x12, 0x1B: 0x13}.get(data[0], data[0])
                return super().write(bytes([op]) + data[1:])

            def read(self, size):
                packet = super().read(size)
                if not packet: return packet
                n = measure.RECORD.size
                values = list(measure.RECORD.unpack(packet[:n]))
                if failure == "event": values[9] |= measure.CV_PHASE
                values[9] = (values[9] & ~measure.PI_TEST) | (measure.MPP_CV if failure == "wrong_mode" else measure.MPPT_CV)
                raw = measure.RECORD.pack(*values)
                tail = packet[n:]
                if tail:
                    diagnostic = list(measure.DIAGNOSTIC_RECORD.unpack(tail))
                    diagnostic[9] |= 32 | 64 | 128 | 2048
                    diagnostic[10] = 25000
                    tail = measure.DIAGNOSTIC_RECORD.pack(*diagnostic)
                    tail = tail[:-2] + binascii.crc_hqx(tail[:-2], 0xFFFF).to_bytes(2, "little")
                return raw[:-2] + binascii.crc_hqx(raw[:-2], 0xFFFF).to_bytes(2, "little") + tail

        for failure in (None, "event", "missing_end", "setpoint", "interrupt", "fault", "wrong_mode"):
            with self.subTest(failure=failure):
                source = Instrument()
                link = CvLink(source)
                link.drop_end = failure == "missing_end"
                link.fault = failure == "fault"
                supply = SPS5162X(Mock(), source, source.identity, 8, 35)
                setter = supply.set_output
                def checked_output(enabled):
                    if enabled:
                        self.assertEqual(link.target, 48000)
                        self.assertEqual(source.current, 4)
                        self.assertEqual(source.voltage, 35)
                        self.assertFalse(link.armed)
                    if not enabled and source.output and failure in (None, "event"):
                        self.assertTrue(link.end_seen, "PWM must stop before PSU OFF")
                    setter(enabled)
                supply.set_output = checked_output
                if failure == "setpoint":
                    supply.set_current_limit = Mock(side_effect=ValueError("readback mismatch"))
                if failure == "interrupt":
                    supply.set_current_limit = Mock(side_effect=KeyboardInterrupt())
                original = cv.runner.capture
                def faster(*args, **kwargs):
                    kwargs.update(pre_seconds=.02, post_seconds=.01, final_hold_s=.1, make_plots=False)
                    return original(*args, **kwargs)
                with tempfile.TemporaryDirectory() as folder, \
                        patch.object(measure.serial, "Serial", return_value=link), \
                        patch.object(cv.SPS5162X, "open", return_value=nullcontext(supply)), \
                        patch.object(cv.runner, "capture", side_effect=faster):
                    result = cv.capture("MOCK", 5, 48, Path(folder), current=4, after_cv=.05 if failure == "event" else None)
                    if failure == "event":
                        self.assertTrue(result["post_cv_hold_complete"])
                        self.assertTrue(result["profile"]["finished_on_event"])
                    self.assertFalse(source.output)
                    self.assertTrue(result["output_off_confirmed"])
                    self.assertEqual(result["complete"], failure in (None, "event"), result)
                    if failure in (None, "event"):
                        self.assertEqual(result["transitions"][0]["phase"], "CV")
                        self.assertTrue(link.end_seen)
                        self.assertEqual(link.arm_conditions, (True, 4))
                    if failure in ("setpoint", "interrupt"):
                        self.assertFalse(link.armed)
                    output = Path(result["folder"])
                    self.assertTrue((output / "measure.bin").exists())
                    self.assertEqual(json.loads((output / "run.json").read_text())["target_mv"], 48000)
                    if failure in (None, "event"):
                        import csv
                        with (output / "measure_mppt.csv").open() as handle:
                            diagnostics = list(csv.DictReader(handle))
                        self.assertTrue(diagnostics)
                        self.assertTrue(all(r["input_target_mv"] == "25000" for r in diagnostics))
                        self.assertTrue(all(r["input_limited"] == "True" and
                                            r["current_backoff"] == "True" for r in diagnostics))



if __name__ == "__main__":
    unittest.main()
