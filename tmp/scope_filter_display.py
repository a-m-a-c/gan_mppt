import sys,time
from pathlib import Path
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
s=WaveSurfer.open()
try:
 for p,v in [('HorScale',2),('HorCenter',8),('VerScale',0.5),('VerCenter',0.4)]:
  q=f'VBS? "return=app.Math.F1.Zoom.{p}"'
  print(p,'before',s.query(q))
  s.instrument.write(f'VBS "app.Math.F1.Zoom.{p} = {v}"')
  print(p,'after',s.query(q))
 time.sleep(2)
 s.instrument.write('HCSU DEV,PNG,DEST,REMOTE,AREA,DSOWINDOW')
 s.instrument.write('SCDP')
 s.instrument.read_termination=None
 b=s.instrument.read_raw()
 Path('tmp/scope_filtered.png').write_bytes(b[b.index(b'\x89PNG'):])
finally:s.close()
