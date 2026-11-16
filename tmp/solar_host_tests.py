from pathlib import Path
p=Path('tools/measure_solar_five.py');s=p.read_text(encoding='utf-8-sig').replace('if 1 <= phase <= 4:', 'if 1 <= phase <= 4 or phase == 6:').replace("                        elif phase == 6:\n                            raise RuntimeError('Solar mode refused or faulted at entry')\n",'').replace("fig.supxlabel('12 V target or converter limit; curves show measured coverage. Sweep is separate from subsequent MPPT.',fontsize=8)","fig.supxlabel(f\"{summary['sweep_min_v']:g} V target or converter limit; curves show measured coverage. Sweep precedes MPPT.\",fontsize=8)")
p.write_text(s)
p=Path('tools/tests/test_solar_five.py');s=p.read_text(encoding='utf-8-sig').replace('import console','import console\nimport time\nfrom unittest.mock import patch')
pos=s.index(' def test_plots_separate_phases')
s=s[:pos]+''' def test_capture_completion_fault_and_interrupt_cleanup(self):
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
    if data[0]==console.OPCODES['solar_five']:self.phase=1
    if data[0]==console.OPCODES['stop'] and 1<=self.phase<=4:self.phase=7
   def read(self,n):
    time.sleep(.01)
    if self.outcome=='interrupt' and self.phase==2 and not self.interrupted:
     self.interrupted=True;raise KeyboardInterrupt
    b=b''
    for ident,(name,size,signed) in console.STREAM.items():
     value=27000 if 'vin' in name else 0
     b+=bytes([ident,size])+value.to_bytes(size,'little',signed=signed)
    value=self.phase | ((31 if 1<=self.phase<=4 else 0)<<24) | (self.index*40<<32)
    b+=bytes([0xB2,8])+value.to_bytes(8,'little')
    if self.phase==1:self.phase=2
    elif self.phase==2:self.phase=4
    elif self.phase==4:self.phase=6 if self.outcome=='fault' else 5
    self.index+=1
    return b
  for outcome in ['done','fault','interrupt']:
   with self.subTest(outcome=outcome),tempfile.TemporaryDirectory() as d:
    link=Link(outcome)
    with patch.object(solar.serial,'Serial',return_value=link):
     result=solar.capture('MOCK',Path(d)/'capture',12,30,60)
    self.assertEqual(result['complete'],outcome=='done',result)
    self.assertTrue(result['shutdown_confirmed'],result)
    self.assertEqual(link.commands[-1],console.OPCODES['stop'])

'''+s[pos:];p.write_text(s)
