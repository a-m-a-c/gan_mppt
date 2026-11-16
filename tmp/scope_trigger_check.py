import sys
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
s=WaveSurfer.open()
try:
 for q in ['TRMD?','C1:ATTN?','C1:VDIV?','C1:OFST?','C1:CPL?','C1:PAVA? MIN','C1:PAVA? MAX','C2:PAVA? MAX','INR?']:
  print(q,s.query(q))
finally:s.close()
