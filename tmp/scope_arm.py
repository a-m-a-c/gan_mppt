import pyvisa,json
from pathlib import Path
p=Path('captures/scope_setup_20261106');r=pyvisa.ResourceManager();s=r.open_resource('USB0::0x05FF::0x1023::LCRY3701N12706::INSTR',timeout=10000,write_termination='\n',read_termination='\n')
s.write('VBS "app.Math.F1.Zoom.HorScale = 2"');s.write('VBS "app.Math.F1.Zoom.VerCenter = 0"');s.write('TRMD SINGLE')
qs=['TDIV?','TRDL?','MSIZ?','TRMD?','TRSE?','C2:TRLV?','BWL?','F1:DEF?','VBS? "return=app.Acquisition.Horizontal.SampleMode"','VBS? "return=app.Acquisition.Horizontal.SamplingRate"']+[f'C{i}:{q}?' for i in [1,2,3] for q in ['VDIV','OFST','ATTN','CPL']]
a={q:s.query(q).strip() for q in qs};print(json.dumps(a,indent=2));(p/'configured_settings.json').write_text(json.dumps(a,indent=2))
s.write('SCDP');s.read_termination=None;b=s.read_raw();(p/'configured.png').write_bytes(b[b.index(b'\x89PNG'):]);s.close();r.close()
