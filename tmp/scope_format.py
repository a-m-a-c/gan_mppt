import sys
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
s=WaveSurfer.open()
try:
 for q in ['CFMT?','CMR?','EXR?']:
  print(q,s.query(q),flush=True)
finally:s.close()
