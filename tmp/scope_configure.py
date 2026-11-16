import pyvisa,json
from pathlib import Path
p=Path('captures/scope_setup_20261106');r=pyvisa.ResourceManager();s=r.open_resource('USB0::0x05FF::0x1023::LCRY3701N12706::INSTR',timeout=20000,write_termination='\n',read_termination='\n');s.chunk_size=1024*1024
# Preserve stopped acquisition before changing the scope setup.
s.read_termination=None
for ch in ['C1','C2','C3']:
 s.write(ch+':WF? ALL');raw=s.read_raw();(p/(ch+'_before_waveform.bin')).write_bytes(raw);print(ch,'saved',len(raw),flush=True)
s.read_termination='\n'
commands=['TRMD STOP','F1:DEF EQN,"C2-C3"','F1:TRA ON','VBS "app.Acquisition.Horizontal.SampleMode = \"RealTime\""','TDIV 2S','MSIZ 10MA','TRDL -8S','TRSE EDGE,SR,C2,HT,OFF','C2:TRSL POS','C2:TRLV 15V','C2:TRCP DC','BWL C1,20MHZ,C2,20MHZ,C3,20MHZ']
for i in [1,2,3]: commands += [f'C{i}:ATTN 1',f'C{i}:CPL D1M',f'C{i}:VDIV 10V',f'C{i}:OFST -20V',f'C{i}:TRA ON']
for c in commands: s.write(c)
settings={}
for q in ['*IDN?','TDIV?','TRDL?','MSIZ?','TRMD?','TRSE?','C2:TRLV?','C2:TRSL?','BWL?','F1:DEF?','VBS? "return=app.Acquisition.Horizontal.SampleMode"','CMR?','EXR?']:
 settings[q]=s.query(q).strip()
(p/'configured_settings.json').write_text(json.dumps(settings,indent=2));print(json.dumps(settings,indent=2))
s.write('HCSU DEV,PNG,DEST,REMOTE,AREA,DSOWINDOW');s.write('SCDP');s.read_termination=None;raw=s.read_raw();pos=raw.find(b'\x89PNG\r\n\x1a\n');assert pos>=0;(p/'configured.png').write_bytes(raw[pos:])
s.close();r.close()
