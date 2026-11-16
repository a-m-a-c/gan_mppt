import sys
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
s=WaveSurfer.open()
for q in ['C4:PAVA? MEAN','C4:PAVA? MIN','C4:PAVA? MAX']:
 print(q,s.query(q))
s.close()
