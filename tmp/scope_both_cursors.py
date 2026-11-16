import sys,time
from pathlib import Path
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
s=WaveSurfer.open()
try:
 print('Type before',s.query('VBS? "return=app.Cursors.Type"'))
 s.instrument.write('VBS \'app.Cursors.Type = "BothRel"\'')
 s.instrument.write('F1:CRST HREF,2.18,HDIF,7.13,VREF,-1.45,VDIF,1.7')
 time.sleep(5)
 for q in ['VBS? "return=app.Cursors.Type"','F1:CRST?','CMR?','EXR?']:
  print(q,s.query(q),flush=True)
 s.instrument.write('HCSU DEV,PNG,DEST,REMOTE,AREA,DSOWINDOW')
 s.instrument.write('SCDP')
 s.instrument.read_termination=None
 b=s.instrument.read_raw()
 Path('tmp/scope_both_cursors.png').write_bytes(b[b.index(b'\x89PNG'):])
finally:s.close()
