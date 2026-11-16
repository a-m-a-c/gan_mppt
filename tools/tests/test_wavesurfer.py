import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from wavesurfer import WaveSurfer


class ScopeTests(unittest.TestCase):
    def scope(self, acquired=True):
        instrument = Mock(resource_name="mock", read_termination="\n")
        instrument.query.side_effect = lambda q: {
            'INR?': 'INR 1' if acquired else 'INR 0',
            'TRMD?': 'TRMD STOP',
            'C4:PAVA? MEAN': 'C4:PAVA MEAN,0 V,OK',
            'C4:PAVA? MIN': 'C4:PAVA MIN,0 V,OK',
            'C4:PAVA? MAX': 'C4:PAVA MAX,0 V,OK',
        }[q]
        instrument.read_raw.return_value = b'prefix\x89PNG\r\n\x1a\nbodyIEND\xaeB`\x82\n'
        scope = WaveSurfer(Mock(), instrument, "LECROY,WS3024,test,9.6")
        scope.armed_at = 1
        return scope

    def test_new_acquisition_saves_png_and_metadata(self):
        scope = self.scope()
        with tempfile.TemporaryDirectory() as tmp:
            result = scope.save_capture(tmp)
            self.assertTrue(result['complete'])
            self.assertTrue((Path(tmp)/'scope.png').read_bytes().startswith(b'\x89PNG'))
            self.assertEqual(scope.instrument.read_termination, '\n')
            self.assertTrue(json.loads((Path(tmp)/'scope.json').read_text())['complete'])

    def test_old_stopped_trace_is_not_saved(self):
        scope = self.scope(acquired=False)
        with tempfile.TemporaryDirectory() as tmp, patch('wavesurfer.time.monotonic', side_effect=[0,26]):
            with self.assertRaises(TimeoutError):
                scope.save_capture(tmp)
            scope.instrument.read_raw.assert_not_called()
            self.assertFalse((Path(tmp)/'scope.png').exists())
            self.assertFalse(json.loads((Path(tmp)/'scope.json').read_text())['complete'])

    def test_no_arm_and_incomplete_png_fail(self):
        for armed in [None, 1]:
            scope = self.scope()
            scope.armed_at = armed
            scope.instrument.read_raw.return_value = b'\x89PNG\r\n\x1a\ntruncated'
            with tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(RuntimeError):
                    scope.save_capture(tmp)
                self.assertFalse((Path(tmp)/'scope.png').exists())

    def test_vbs_header_parsing(self):
        scope = self.scope()
        scope.instrument.query.side_effect = None
        scope.instrument.query.return_value = 'VBS RealTime'
        self.assertEqual(scope.query('VBS? "return=app.Acquisition.Horizontal.SampleMode"'), 'RealTime')

    def test_long_profile_rejected_before_configuration(self):
        scope = self.scope()
        with self.assertRaises(ValueError):
            scope.arm(20)
        scope.instrument.write.assert_not_called()

    def test_borrowed_manager_survives_scope_close_and_failed_open(self):
        manager = Mock()
        instrument = manager.open_resource.return_value
        instrument.query.return_value = 'LECROY,WS3024,test,9.6'
        scope = WaveSurfer.open('mock', manager=manager)
        scope.close()
        instrument.close.assert_called_once()
        manager.close.assert_not_called()
        instrument.query.return_value = 'Wrong instrument'
        with self.assertRaises(RuntimeError):
            WaveSurfer.open('mock', manager=manager)
        manager.close.assert_not_called()


if __name__ == '__main__':
    unittest.main()
