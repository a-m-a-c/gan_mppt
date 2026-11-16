import csv,json
from pathlib import Path
import numpy as np
p=Path('captures/measure_effiency/300kHz/continuous/20261107-095250-460885_measure_mppt_profile')
r=json.loads((p/'run.json').read_text());meta=json.loads((p/'efficiency_capture.json').read_text())
start=r['profile']['profile_start_s']+meta['warmup_seconds'];end=start+600
rows=[]
with (p/'measure.csv').open(newline='') as f:
 for row in csv.DictReader(f):
  t=float(row['t_host_s'])
  if not start<=t<end:continue
  if not (row['valid']=='True' and row['switching']=='True' and row['fault']=='False' and row['restore_failed']=='False' and row['channel']=='A'):continue
  pi=float(row['vin_mv'])*float(row['iin_ma'])/1e6
  po=float(row['vout_mv'])*float(row['iout_ma'])/1e6
  if pi>=25:rows.append((pi,100*po/pi,pi-po))
a=np.array(rows);np.save('tmp/efficiency_raw.npy',a)
print('n',len(a),'quantiles min 1% median 99% max',np.quantile(a,[0,.01,.5,.99,1],axis=0).tolist())
