import sys,time
from pathlib import Path
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
s=WaveSurfer.open()
try:
 print('Trigger mode:',s.query('TRMD?'))
 for c in ['C2:VDIV 50MV','C2:OFST -0.1V','VBS "app.Math.F1.Zoom.VerScale = 0.05"','VBS "app.Math.F1.Zoom.VerCenter = 0.04"']:
  s.instrument.write(c)
 for q in ['C2:VDIV?','C2:OFST?','CMR?','EXR?']:
  print(q,s.query(q))
 time.sleep(10)
 s.instrument.write('HCSU DEV,PNG,DEST,REMOTE,AREA,DSOWINDOW')
 s.instrument.write('SCDP')
 s.instrument.read_termination=None
 b=s.instrument.read_raw()
 Path('tmp/scope_current_enlarged.png').write_bytes(b[b.index(b'\x89PNG'):])
finally:s.close()
