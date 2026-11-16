import pyvisa,json
from pathlib import Path
p=Path('captures/scope_setup_20261106');r=pyvisa.ResourceManager();s=r.open_resource('USB0::0x05FF::0x1023::LCRY3701N12706::INSTR',timeout=10000,write_termination='\n',read_termination='\n')
s.write('VBS "app.Math.F1.Zoom.HorScale = 20"')
for q in ['VBS? "return=app.Math.F1.Zoom.HorScale"','VBS? "return=app.Math.F1.Zoom.HorCenter"','VBS? "return=app.Math.F1.Zoom.VerCenter"','TDIV?','TRDL?','VBS? "return=app.Acquisition.Horizontal.SampleMode"']:
 print(q,s.query(q).strip(),flush=True)
s.write('SCDP');s.read_termination=None;b=s.read_raw();(p/'configured.png').write_bytes(b[b.index(b'\x89PNG'):]);s.close();r.close()
