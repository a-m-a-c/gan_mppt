import sys
from pathlib import Path
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
s=WaveSurfer.open()
for q in ['TRMD?','INR?','CMR?','EXR?']:
 print(q,s.query(q))
s.instrument.write('HCSU DEV,PNG,DEST,REMOTE,AREA,DSOWINDOW');s.instrument.write('SCDP');s.instrument.read_termination=None;b=s.instrument.read_raw();Path('tmp/scope_now.png').write_bytes(b[b.index(b'\x89PNG'):]);s.close()
