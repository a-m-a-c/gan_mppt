import sys
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
s=WaveSurfer.open()
try:
 for c in ['TRMD STOP','C1:ATTN 1','C1:CPL D1M','C1:VDIV 10V','C1:OFST -20V','C1:TRA ON','TRSE EDGE,SR,C1,HT,OFF','C1:TRSL POS','C1:TRLV 15V','C1:TRCP DC']:
  s.instrument.write(c)
 for q in ['TRSE?','C1:TRLV?','C1:TRSL?','C1:CPL?','C1:ATTN?']:
  print(q,s.query(q))
finally:s.close()
