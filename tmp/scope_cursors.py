import sys,time
from pathlib import Path
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
s=WaveSurfer.open()
try:
 for p,v in [('HorScale',0.2),('HorCenter',6.7),('VerScale',0.02),('VerCenter',0.04)]:
  s.instrument.write(f'VBS "app.Math.F1.Zoom.{p} = {v}"')
 s.instrument.write('CRS HREL,DELTA')
 s.instrument.write('F1:CRST HREF,2.22,HDIF,7.16')
 time.sleep(10)
 for q in ['CRS?','F1:CRST?','CMR?','EXR?']:
  print(q,s.query(q),flush=True)
 s.instrument.write('HCSU DEV,PNG,DEST,REMOTE,AREA,DSOWINDOW')
 s.instrument.write('SCDP')
 s.instrument.read_termination=None
 raw=s.instrument.read_raw()
 Path('tmp/scope_cursors.png').write_bytes(raw[raw.index(b'\x89PNG'):])
finally:s.close()
