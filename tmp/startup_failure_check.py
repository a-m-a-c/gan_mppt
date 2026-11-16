import csv
from pathlib import Path
r=list(csv.DictReader(Path('captures/20261106-183821-773389_measure_mppt_profile/measure.csv').open()))
r=[x for x in r if x['vin_mv'] and 24.14<float(x['t_s'])<35]
for sec in range(24,35):
 q=[x for x in r if sec<=float(x['t_s'])<sec+1]
 if q:print(sec,'Vin range V',min(float(x['vin_mv']) for x in q)/1000,max(float(x['vin_mv']) for x in q)/1000,'Iin range A',min(float(x['iin_ma']) for x in q)/1000,max(float(x['iin_ma']) for x in q)/1000)
lo=hi=float(r[0]['vin_mv']); start=float(r[0]['t_s']); longest=0
for x in r:
 v=float(x['vin_mv']);t=float(x['t_s']);lo=min(lo,v);hi=max(hi,v)
 if hi-lo>200:lo=hi=v;start=t
 longest=max(longest,t-start)
print('Longest firmware-style <=200mV stable window seconds:',longest)
