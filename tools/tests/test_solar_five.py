from pathlib import Path
import sys,shutil,subprocess,tempfile,unittest,csv,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import measure_solar_five as solar
import console
import time
from unittest.mock import patch

class SolarTests(unittest.TestCase):
 def test_configuration(self):
  self.assertEqual(solar.configuration(12,30,60),b'\xe0\x2e\x1e\x00\x3c\x00')
  for values in [(float('nan'),30,60),(12,29,60),(12,30,0),(12,30,601),(31,30,60)]:
   with self.assertRaises(ValueError):solar.configuration(*values)

 def test_firmware(self):
  compiler=shutil.which('gcc')
  if not compiler:self.skipTest('Host GCC unavailable')
  root=Path(__file__).resolve().parents[2]
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'main.h').write_text('#include <stdint.h>\nuint32_t HAL_GetTick(void);\n')
   args=[compiler,'-std=c11','-Wall','-Wextra','-Werror','-I',str(p)]
   for include in ['Inc','Inc/app','Inc/app/modes','Inc/drivers']:
    args+=['-I',str(root/'firmware'/include)]
   args += [str(root/'tools/tests/solar_five_harness.c'),str(root/'firmware/Src/app/modes/mode_solar_five.c'),'-lm','-o',str(p/'test.exe')]
   r=subprocess.run(args,capture_output=True,text=True);self.assertEqual(r.returncode,0,r.stderr)
   r=subprocess.run([str(p/'test.exe')],capture_output=True,text=True);self.assertEqual(r.returncode,0,r.stderr)

 def test_capture_completion_fault_and_interrupt_cleanup(self):
  class Link:
   def __init__(self, outcome):
    self.phase=0;self.outcome=outcome;self.index=0;self.commands=[];self.interrupted=False
   def __enter__(self):return self
   def __exit__(self,*args):pass
   def reset_input_buffer(self):pass
   @property
   def in_waiting(self):return 1
   def write(self,data):
    self.commands.append(data[0])
    if data[0] in (console.OPCODES['solar_five'],console.OPCODES['solar_selected']):self.phase=1
    if data[0]==console.OPCODES['stop'] and self.outcome=='selected' and self.phase>0:self.phase=7
    if data[0]==console.OPCODES['stop'] and 1<=self.phase<=4:self.phase=7
   def read(self,n):
    time.sleep(.01)
    if self.outcome=='interrupt' and self.phase==2 and not self.interrupted:
     self.interrupted=True;raise KeyboardInterrupt
    b=b''
    for ident,(name,size,signed) in console.STREAM.items():
     value=27000 if 'vin' in name else 0
     b+=bytes([ident,size])+value.to_bytes(size,'little',signed=signed)
    value=self.phase | (((1 if self.outcome=='selected' else 31) if 1<=self.phase<=4 else 0)<<24) | (self.index*40<<32)
    b+=bytes([0xB2,8])+value.to_bytes(8,'little')
    if self.phase==1:self.phase=2
    elif self.phase==2:self.phase=4
    elif self.phase==4:self.phase=6 if self.outcome=='fault' else 5
    self.index+=1
    return b
  for outcome in ['done','fault','interrupt','selected']:
   with self.subTest(outcome=outcome),tempfile.TemporaryDirectory() as d:
    link=Link(outcome)
    with patch.object(solar.serial,'Serial',return_value=link):
     result=solar.capture('MOCK',Path(d)/'capture',12,30,60,
      channel_mask=1 if outcome=='selected' else 31,
      on_row=(lambda r:r['phase']=='auto') if outcome=='selected' else None)
    self.assertEqual(result['complete'],outcome in ('done','selected'),result)
    self.assertTrue(result['shutdown_confirmed'],result)
    self.assertEqual(link.commands[-1],console.OPCODES['stop'])

 def test_plots_separate_phases(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'run.json').write_text(json.dumps(dict(complete=True,sweep_min_v=12)))
   with (p/'telemetry.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,solar.FIELDS);w.writeheader()
    for phase,base in [('baseline',0),('sweep',2),('auto',34)]:
     for k in range(20):
      row=dict.fromkeys(console.STREAM_NAMES,0)
      for i,names in enumerate(console.CHANNEL_FIELDS.values()):
       v,amps,vo,io,duty=names
       row.update({v:int((30-k*.7 if phase=='sweep' else 27-i*.3)*1000),amps:1000+i*1000,vo:48000,io:500,duty:400})
      row.update(host_s=base+k*.05,mcu_s=base+k*.05,phase=phase,done_mask=0,limited_mask=0,running_mask=0 if phase=='auto' and k<3 else 31)
      w.writerow(row)
   reports=solar.plot(p)
   self.assertTrue(all(r['sweep_points']==20 for r in reports.values()))
   self.assertTrue(all(r['auto_switching_observed'] for r in reports.values()))
   self.assertTrue(all(r['active_points']==17 for r in reports.values()))
   self.assertTrue((p/'solar_active_region.png').exists())
   self.assertTrue((p/'solar_iv.png').exists());self.assertFalse(list(p.glob('*.svg')))
   # Keep a reviewable synthetic rendering, explicitly separate from real captures.
   target=Path('tmp/solar_five_plot_check');target.mkdir(parents=True,exist_ok=True)
   for f in p.glob('*.png'):shutil.copyfile(f,target/f.name)

if __name__=='__main__':unittest.main()
