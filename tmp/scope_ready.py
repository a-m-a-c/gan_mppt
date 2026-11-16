import sys
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
s=WaveSurfer.open()
for q in ['TRMD?','VBS? "return=app.Acquisition.IsTriggerReady"','INR?','C4:VDIV?','C4:ATTN?']:
 print(q,repr(s.query(q)))
s.close()
