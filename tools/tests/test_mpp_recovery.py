from pathlib import Path
import csv,json,shutil,subprocess,sys,tempfile,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import measure_mpp_recovery as recovery
import measure_solar_five as solar
import console

class RecoveryTests(unittest.TestCase):
 def row(self,t,phase='auto',running=1):
  return dict(mcu_s=t,host_s=t,phase=phase,running_mask=running)
 def test_prompts_and_duration(self):
  prompts=[];s=recovery.RecoverySequence(prompt=prompts.append)
  self.assertFalse(s.sample(self.row(0,'sweep')))
  s.sample(self.row(34,running=0));s.sample(self.row(36));s.sample(self.row(45.9))
  self.assertFalse(prompts)
  s.sample(self.row(46));self.assertIn('SHADE',prompts[-1])
  s.sample(self.row(50));self.assertEqual(s.stage,'shade_prompt')
  s.answers.put(None);s.sample(self.row(51));self.assertEqual(s.stage,'shaded')
  s.sample(self.row(80.9));self.assertEqual(len(prompts),1)
  s.sample(self.row(81));self.assertIn('UNSHADE',prompts[-1])
  s.answers.put(None);s.sample(self.row(83));self.assertEqual(s.stage,'recovery')
  self.assertFalse(s.sample(self.row(112.9)));self.assertTrue(s.sample(self.row(113)))
  self.assertTrue(s.completed)
 def test_prompt_timeout_and_input_error(self):
  for error in [None,EOFError('closed')]:
   s=recovery.RecoverySequence(prompt=lambda x:None);s.sample(self.row(0));s.sample(self.row(10))
   if error:s.answers.put(error)
   with self.assertRaises((TimeoutError,RuntimeError)):s.sample(self.row(71))
 def test_auto_channel_mask_firmware(self):
  cc=shutil.which('gcc')
  if not cc:self.skipTest('GCC unavailable')
  root=Path(__file__).resolve().parents[2]
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'main.h').write_text('#include <stdint.h>\nuint32_t HAL_GetTick(void);\n')
   args=[cc,'-std=c11','-Wall','-Wextra','-Werror','-I',str(p)]
   for include in ['Inc','Inc/app','Inc/app/modes','Inc/drivers','Inc/app/control','Inc/app/control/controllers']:
    args+=['-I',str(root/'firmware'/include)]
   args += [str(root/'tools/tests/auto_selection_harness.c'),str(root/'firmware/Src/app/modes/mode_auto.c'),'-o',str(p/'test.exe')]
   r=subprocess.run(args,capture_output=True,text=True);self.assertEqual(r.returncode,0,r.stderr)
   r=subprocess.run([str(p/'test.exe')],capture_output=True,text=True);self.assertEqual(r.returncode,0,r.stderr)
 def test_plot_phase_labels(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'run.json').write_text(json.dumps(dict(complete=True)))
   events=[dict(event=e,mcu_s=t,host_s=t) for e,t in [('baseline',34),('shade_prompt',44),('shaded',46),('unshade_prompt',76),('recovery',78),('completed',108)]]
   (p/'events.json').write_text(json.dumps(dict(events=events)))
   with (p/'telemetry.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,solar.FIELDS);w.writeheader()
    for k in range(1080):
     t=k/10;phase='sweep' if t<30 else 'auto';v=30-t*.5 if phase=='sweep' else 27
     amps=2 if 44<=t<78 else 7
     row=dict.fromkeys(console.STREAM_NAMES,0)
     row.update(mcu_s=t,host_s=t,phase=phase,running_mask=1,done_mask=0,limited_mask=0,vin_mv=v*1000,iin_ma=amps*1000)
     w.writerow(row)
   recovery.plot_recovery(p)
   with (p/'recovery_points.csv').open() as f:points=list(csv.DictReader(f))
   self.assertEqual(next(r['stage'] for r in points if r['mcu_s']=='45.0'),'prompt_or_startup')
   self.assertEqual(next(r['stage'] for r in points if r['mcu_s']=='50.0'),'shaded')
   self.assertEqual(next(r['stage'] for r in points if r['mcu_s']=='80.0'),'recovery')
   target=Path('tmp/recovery_plot_check');target.mkdir(parents=True,exist_ok=True)
   for f in p.glob('*.png'):shutil.copyfile(f,target/f.name)

if __name__=='__main__':unittest.main()
