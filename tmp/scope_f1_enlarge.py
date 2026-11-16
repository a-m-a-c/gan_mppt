import sys,time
from pathlib import Path
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
s=WaveSurfer.open()
try:
 s.instrument.write('C2:VDIV 500MV')
 s.instrument.write('C2:OFST -1.2V')
 time.sleep(10)
 s.instrument.write('VBS "app.Math.F1.Zoom.VerScale = 0.05"')
 s.instrument.write('VBS "app.Math.F1.Zoom.VerCenter = 0.04"')
 time.sleep(10)
 for q in ['C2:VDIV?','C2:OFST?','VBS? "return=app.Math.F1.Zoom.VerScale"','CMR?','EXR?']:
  print(q,s.query(q))
 s.instrument.write('HCSU DEV,PNG,DEST,REMOTE,AREA,DSOWINDOW')
 s.instrument.write('SCDP')
 s.instrument.read_termination=None
 b=s.instrument.read_raw()
 Path('tmp/scope_f1_enlarged.png').write_bytes(b[b.index(b'\x89PNG'):])
finally:s.close()
