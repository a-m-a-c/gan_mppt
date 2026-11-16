import sys,time
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
s=WaveSurfer.open()
try:
 for c in ['TRMD STOP','TDIV 100MS','TRDL 0S','TRMD SINGLE']:
  s.instrument.write(c)
 print('clear',s.query('INR?'),flush=True)
 time.sleep(2)
 s.instrument.write('FRTR')
 for i in range(8):
  print(i,s.query('INR?'),s.query('TRMD?'),flush=True);time.sleep(1)
finally: s.instrument.write('TRMD STOP');s.close()
