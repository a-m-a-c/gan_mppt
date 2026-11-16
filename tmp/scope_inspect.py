import pyvisa,json
from pathlib import Path
p=Path('captures/scope_setup_20261106');p.mkdir(exist_ok=True)
r=pyvisa.ResourceManager();s=r.open_resource('USB0::0x05FF::0x1023::LCRY3701N12706::INSTR',timeout=10000,write_termination='\n',read_termination='\n')
settings={}
for cmd in ['*IDN?','TDIV?','TRMD?','TRSE?','TRDL?','MSIZ?','HCSU?']+[f'C{i}:{q}?' for i in range(1,5) for q in ['VDIV','OFST','ATTN','CPL','TRA']]:
 try: settings[cmd]=s.query(cmd).strip()
 except Exception as e: settings[cmd]=str(e)
print(json.dumps(settings,indent=2));(p/'before_settings.json').write_text(json.dumps(settings,indent=2))
s.write('HCSU DEV,PNG,DEST,REMOTE,AREA,DSOWINDOW');s.write('SCDP');s.read_termination=None
raw=s.read_raw();start=raw.find(b'\x89PNG\r\n\x1a\n')
if start<0: raise RuntimeError(f'No PNG header: {raw[:80]!r}')
(p/'before.png').write_bytes(raw[start:]);print('Saved screenshot',len(raw))
s.close();r.close()
