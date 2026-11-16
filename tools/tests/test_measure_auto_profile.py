from pathlib import Path
import sys,tempfile,unittest
from threading import Lock
from types import SimpleNamespace
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import measure_auto_profile as runner
from current_profile import CurrentStep
from sps5162x import SPS5162X
from test_sps5162x import Instrument
import console

class AutoProfileTests(unittest.TestCase):
    def setup_devices(self):
        instrument=Instrument()
        supply=SPS5162X(Mock(),instrument,instrument.identity,8,35)
        board=SimpleNamespace(lock=Lock(),latest=dict.fromkeys(console.STREAM_NAMES,0),
                              parser=SimpleNamespace(frames=1),running=True,send=Mock())
        board.latest['duty']=400
        return instrument,supply,board

    def test_success_stops_and_turns_off(self):
        instrument,supply,board=self.setup_devices()
        with tempfile.TemporaryDirectory() as tmp:
            result=runner.capture_auto_profile(supply,board,[CurrentStep(0,8)],output_dir=tmp,final_hold_s=.1)
            self.assertTrue(result['complete'],result)
            self.assertTrue(result['output_off_confirmed'])
            self.assertFalse(instrument.output)
            self.assertIn(unittest.mock.call(console.OPCODES['auto']),board.send.call_args_list)
            self.assertEqual(board.send.call_args_list[-1],unittest.mock.call(console.OPCODES['stop']))
            self.assertTrue((Path(result['folder'])/'telemetry.csv').exists())

    def test_cancel_still_stops_and_turns_off(self):
        instrument,supply,board=self.setup_devices()
        with tempfile.TemporaryDirectory() as tmp,patch.object(runner,'run_current_profile',side_effect=KeyboardInterrupt):
            result=runner.capture_auto_profile(supply,board,[CurrentStep(0,8)],output_dir=tmp,final_hold_s=.1)
            self.assertFalse(result['complete'])
            self.assertTrue(result['interrupted'])
            self.assertFalse(instrument.output)
            self.assertEqual(board.send.call_args_list[-1],unittest.mock.call(console.OPCODES['stop']))

    def test_scope_arm_failure_never_enables_supply(self):
        instrument,supply,board=self.setup_devices()
        scope=Mock(trigger_requested_at=None)
        scope.arm.side_effect=RuntimeError('not armed')
        with tempfile.TemporaryDirectory() as tmp:
            result=runner.capture_auto_profile(supply,board,[CurrentStep(0,8)],output_dir=tmp,scope=scope)
            self.assertFalse(result['complete'])
            self.assertNotIn(':SOURce:OUTPut 1',instrument.commands)
            scope.save_capture.assert_not_called()

    def test_scope_failure_marks_capture_failed(self):
        instrument,supply,board=self.setup_devices()
        scope=Mock(trigger_requested_at=1)
        scope.save_capture.side_effect=TimeoutError('no acquisition')
        with tempfile.TemporaryDirectory() as tmp:
            result=runner.capture_auto_profile(supply,board,[CurrentStep(0,8)],output_dir=tmp,scope=scope,final_hold_s=.1)
            self.assertFalse(result['complete'])
            self.assertIn('scope_error',result)
            self.assertFalse(instrument.output)

if __name__=='__main__':unittest.main()
