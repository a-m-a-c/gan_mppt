import sys,time,json
from pathlib import Path
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
p=Path('captures/scope_c2_check_20261106');s=WaveSurfer.open()
try:
 for c in ['TRMD STOP','C2:VDIV 20MV','C2:OFST -50MV','TDIV 100MS','TRDL 0S']:
  s.instrument.write(c)
 s.query('INR?');s.instrument.write('TRMD SINGLE');time.sleep(2);s.instrument.write('FRTR')
 deadline=time.monotonic()+5
 while not int(s.query('INR?')) & 1:
  if time.monotonic()>deadline:raise TimeoutError('No new acquisition')
  time.sleep(.2)
 a={q:s.query(q) for q in ['C2:VDIV?','C2:OFST?','C2:PAVA? MEAN','C2:PAVA? MIN','C2:PAVA? MAX','C2:PAVA? SDEV']};print(json.dumps(a),flush=True);(p/'baseline.json').write_text(json.dumps(a,indent=2))
 s.instrument.write('HCSU DEV,PNG,DEST,REMOTE,AREA,DSOWINDOW');s.instrument.write('SCDP');s.instrument.read_termination=None;b=s.instrument.read_raw();(p/'baseline.png').write_bytes(b[b.index(b'\x89PNG'):]);s.instrument.read_termination='\n'
finally:
 for c in ['TRMD STOP','C2:VDIV 200MV','C2:OFST -400MV','TDIV 2S','TRDL -8S']:
  s.instrument.write(c)
 s.close()
