import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import measure_efficiency as efficiency
from current_profile import validate_profile


class EfficiencyWarmupTests(unittest.TestCase):
    def test_fixed_voltage_profile_and_ack_gate(self):
        import measure
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/'run.json').write_text(json.dumps({'complete':True}))
            def capture(supply,port,steps,**kw):
                validate_profile(steps,35,35,8,kw['final_hold_s'],.5)
                self.assertEqual(len(steps),77)
                self.assertEqual([s.current_a for s in steps[1:]],[i/10 for i in range(80,4,-1)])
                self.assertEqual(steps[1].time_s,60)
                self.assertEqual(steps[-1].time_s+kw['final_hold_s'],250)
                self.assertEqual(kw['capture_command'],'efficiency')
                self.assertEqual(kw['voltage_limit_v'],30)
                self.assertFalse(kw['startup_ready'].is_set())
                kw['on_measurement_sample'](dict(end=False,fault=False,channel='A',flags=measure.EFFICIENCY,
                    t_host_s=0,valid=True,switching=False))
                self.assertFalse(kw['command_queue'].empty())
                kw['on_diagnostic'](dict(channel='A',updated=True,target_mv=27000,t_s=.04,t_host_s=.05))
                self.assertTrue(kw['startup_ready'].is_set())
                return {'folder':str(folder),'complete':True,'output_off_confirmed':True}
            args=['measure_efficiency.py','--port','COM6','--kind','staircase','--fixed-vin','27',
                  '--warmup-seconds','60']
            with patch.object(sys,'argv',args),patch.object(efficiency.SPS5162X,'open'), \
                 patch.object(efficiency.runner,'capture',side_effect=capture),patch.object(efficiency,'plot'):
                self.assertEqual(efficiency.main(),0)
            meta=json.loads((folder/'efficiency_capture.json').read_text())
            self.assertEqual(meta['sweep_duration_seconds'],190)
            self.assertEqual(meta['fixed_vin_v'],27)

    def test_fixed_voltage_windows_use_verification_and_skip_short_hold(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/'run.json').write_text(json.dumps({'complete':False,'stop_requested_s':308,
                                                     'profile':{'profile_start_s':0}}))
            (folder/'efficiency_capture.json').write_text(json.dumps(dict(warmup_seconds=300,
                fixed_vin_v=27,settle_seconds=1,average_seconds=1)))
            with (folder/'profile.csv').open('w',newline='') as f:
                w=csv.writer(f);w.writerow(['command_start_s','setpoint_verified_s','requested_current_a'])
                w.writerows([[0,.1,8],[300,300.1,8],[302.5,302.6,7.9],[305,306.5,7.8]])
            with (folder/'measure.csv').open('w',newline='') as f:
                w=csv.writer(f);w.writerow(['t_host_s','valid','switching','fault','restore_failed','channel',
                                           'vin_mv','iin_ma','vout_mv','iout_ma'])
                for t in [299,300.9,301.2,301.8,302.2,303.7,304.3,305.2,307.8]:
                    good=301.1<=t<302.1 or 303.6<=t<304.6
                    w.writerow([t,True,True,False,False,'A',27000,1000,27000,950 if good else 100])
            efficiency.plot(folder,'staircase',300)
            with (folder/'comparison/conversion_efficiency.csv').open() as f:rows=list(csv.DictReader(f))
            self.assertEqual(len(rows),2)
            self.assertTrue(all(float(r['efficiency_pct'])==95 for r in rows))
            self.assertTrue(all(float(r['mean_vin_v'])==27 for r in rows))
            meta=json.loads((folder/'comparison/conversion_efficiency.json').read_text())
            self.assertEqual(meta['skipped_incomplete_windows_a'],[7.8])

    def test_fixed_voltage_bad_config_never_opens_supply(self):
        for extra in [['--step-a','0'],['--step-a','.11'],['--settle-seconds','.5'],
                      ['--average-seconds','0'],['--average-seconds','5'],['--frequency-khz','600']]:
            args=['measure_efficiency.py','--port','COM6','--kind','staircase','--fixed-vin','27',
                  '--warmup-seconds','300']+extra
            with patch.object(sys,'argv',args),patch.object(efficiency.SPS5162X,'open') as opened:
                self.assertEqual(efficiency.main(),1)
                opened.assert_not_called()

    def test_warmup_then_descending_sweep(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/'run.json').write_text(json.dumps({'complete':True}))
            def capture(supply,port,steps,**kwargs):
                validate_profile(steps,35,35,8,kwargs['final_hold_s'],.5)
                self.assertEqual(port,'COM6')
                self.assertEqual((steps[0].time_s,steps[0].current_a),(0,8))
                self.assertEqual((steps[1].time_s,steps[1].current_a),(300,8))
                self.assertEqual((steps[-1].time_s,steps[-1].current_a),(900,.5))
                self.assertTrue(all(b.current_a<=a.current_a for a,b in zip(steps,steps[1:])))
                self.assertEqual(kwargs['final_hold_s'],0)
                return {'folder':str(folder),'complete':True,'output_off_confirmed':True}
            args=['measure_efficiency.py','--port','COM6','--kind','continuous','--frequency-khz','300',
                  '--warmup-seconds','300']
            with patch.object(sys,'argv',args), patch.object(efficiency.SPS5162X,'open') as opened, \
                 patch.object(efficiency.runner,'capture',side_effect=capture),patch.object(efficiency,'plot'):
                opened.return_value.__enter__.return_value=Mock()
                self.assertEqual(efficiency.main(),0)
            meta=json.loads((folder/'efficiency_capture.json').read_text())
            self.assertEqual(meta['warmup_seconds'],300)
            self.assertEqual(meta['sweep_direction'],'descending')

    def test_replay_excludes_warmup_and_includes_whole_sweep(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/'run.json').write_text(json.dumps({'complete':True,'profile':{'profile_start_s':2}}))
            (folder/'efficiency_capture.json').write_text(json.dumps({'warmup_seconds':300}))
            fields=['t_host_s','valid','switching','fault','restore_failed','channel',
                    'vin_mv','iin_ma','vout_mv','iout_ma']
            with (folder/'measure.csv').open('w',newline='') as f:
                writer=csv.writer(f);writer.writerow(fields)
                for second in range(910):
                    # Warm-up/tail have deliberately different efficiency from the sweep.
                    output_ma=950 if 302<=second<902 else 100
                    writer.writerow([second+.5,True,True,False,False,'A',10000,1000,10000,output_ma])
            efficiency.plot(folder,'continuous',300)
            with (folder/'comparison/conversion_efficiency.csv').open() as f:
                rows=list(csv.DictReader(f))
            self.assertEqual(len(rows),120)
            self.assertEqual(float(rows[0]['start_host_s']),302)
            self.assertEqual(float(rows[-1]['end_host_s']),902)
            self.assertTrue(all(abs(float(r['efficiency_pct'])-95)<1e-9 for r in rows))

    def test_invalid_warmup_never_opens_supply(self):
        for value in ['-1','nan','inf','3000']:
            args=['measure_efficiency.py','--port','COM6','--kind','continuous','--warmup-seconds',value]
            with patch.object(sys,'argv',args),patch.object(efficiency.SPS5162X,'open') as opened:
                with self.assertRaises(SystemExit):efficiency.main()
                opened.assert_not_called()


if __name__=='__main__':unittest.main()
