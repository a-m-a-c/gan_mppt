import sys,json
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
s=WaveSurfer.open()
try:
 for c in ['TRMD STOP','C2:ATTN 1','C2:CPL D1M','C2:VDIV 200MV','C2:OFST -400MV','C2:TRA ON','TRSE EDGE,SR,C2,HT,OFF','C2:TRSL POS','C2:TRLV 100MV','C2:TRCP DC']:
  s.instrument.write(c)
 print(json.dumps({q:s.query(q) for q in ['C2:ATTN?','C2:CPL?','C2:VDIV?','C2:OFST?','C2:TRLV?','TRSE?','TRMD?']},indent=2))
finally: s.close()
