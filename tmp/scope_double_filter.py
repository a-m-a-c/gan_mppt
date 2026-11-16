import sys,time
from pathlib import Path
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
s=WaveSurfer.open()
try:
 print('F2 before',s.query('F2:DEF?'))
 for c in ['F2:DEF EQN,"ERES(C2)",BITS,3','F2:TRA OFF','F1:DEF EQN,"ERES(F2)",BITS,3']:
  s.instrument.write(c)
 time.sleep(10)
 for p,v in [('HorScale',2),('HorCenter',8),('VerScale',0.01),('VerCenter',0.04)]:
  s.instrument.write(f'VBS "app.Math.F1.Zoom.{p} = {v}"')
 time.sleep(10)
 for q in ['F1:DEF?','F2:DEF?','CMR?','EXR?']:
  print(q,s.query(q))
 s.instrument.write('HCSU DEV,PNG,DEST,REMOTE,AREA,DSOWINDOW')
 s.instrument.write('SCDP')
 s.instrument.read_termination=None
 b=s.instrument.read_raw()
 Path('tmp/scope_f1_double_filter.png').write_bytes(b[b.index(b'\x89PNG'):])
finally:s.close()
