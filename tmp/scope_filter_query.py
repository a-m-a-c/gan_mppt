import sys
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
s=WaveSurfer.open()
try:
 for q in ['C3:VDIV?','C3:OFST?','C2:VDIV?','C2:OFST?','VBS? "return=app.Acquisition.C2.EnhanceResType"','CMR?','EXR?']:
  print(q,s.query(q))
finally:s.close()
