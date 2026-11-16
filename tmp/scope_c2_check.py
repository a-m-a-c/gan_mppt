import sys,time,json
from pathlib import Path
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
p=Path('captures/scope_c2_check_20261106');p.mkdir(exist_ok=True)
s=WaveSurfer.open()
try:
 before={q:s.query(q) for q in ['TRMD?','TDIV?','TRDL?','C2:ATTN?','C2:VDIV?','C2:OFST?','C2:CPL?','C2:TRA?','C2:TRLV?','BWL?']}
 print('SETTINGS',json.dumps(before),flush=True)
 s.instrument.write('TRMD STOP');s.instrument.write('TDIV 100MS');s.instrument.write('TRDL 0S');s.query('INR?');s.instrument.write('TRMD SINGLE');time.sleep(2);s.instrument.write('FRTR')
 deadline=time.monotonic()+5
 while not int(s.query('INR?')) & 1:
  if time.monotonic()>deadline:raise TimeoutError('No fresh acquisition')
  time.sleep(.2)
 readings={q:s.query(q) for q in ['C2:PAVA? MEAN','C2:PAVA? MIN','C2:PAVA? MAX','C2:PAVA? SDEV','C1:PAVA? MEAN','C4:PAVA? MEAN']}
 print('READINGS',json.dumps(readings),flush=True)
 (p/'readings.json').write_text(json.dumps({'settings':before,'readings':readings,'c2_v_per_a':.1},indent=2))
 s.instrument.write('HCSU DEV,PNG,DEST,REMOTE,AREA,DSOWINDOW');s.instrument.write('SCDP');s.instrument.read_termination=None;b=s.instrument.read_raw();(p/'scope.png').write_bytes(b[b.index(b'\x89PNG'):]);s.instrument.read_termination='\n'
finally:
 s.instrument.write('TRMD STOP')
 if 'before' in locals():
  s.instrument.write('TDIV '+before['TDIV?']);s.instrument.write('TRDL '+before['TRDL?'])
 s.close()
