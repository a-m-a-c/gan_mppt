import sys,time
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
s=WaveSurfer.open()
try:
 for c in ['TRMD STOP','C4:VDIV 500MV','TDIV 100MS','TRDL 0S','TRMD SINGLE']:
  s.instrument.write(c)
 time.sleep(2);s.instrument.write('FRTR');time.sleep(2)
 for q in ['C4:PAVA? MEAN','C4:PAVA? MIN','C4:PAVA? MAX']:
  print(q,s.query(q))
finally:
 s.instrument.write('TRMD STOP');s.instrument.write('TDIV 2S');s.instrument.write('TRDL -8S');s.close()
