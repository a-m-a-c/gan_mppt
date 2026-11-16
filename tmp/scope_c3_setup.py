import sys
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
s=WaveSurfer.open()
try:
 for c in ['TRMD STOP','C3:ATTN 1','C3:CPL D1M','C3:VDIV 10V','C3:OFST -30V','C3:TRA ON']:s.instrument.write(c)
 for q in ['C3:ATTN?','C3:VDIV?','C3:OFST?','C3:CPL?']:print(q,s.query(q))
finally:s.close()
