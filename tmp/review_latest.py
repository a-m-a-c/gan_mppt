import csv, statistics as s
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
p=Path('captures/20261106-171251-749344_measure_mppt_profile')
r=list(csv.DictReader((p/'measure.csv').open())); r=[x for x in r if x['vin_mv']]; d=list(csv.DictReader((p/'measure_mppt.csv').open()))
for a,b in [(4.22,7.12),(7.5,12.12),(12.5,17.13),(17.5,22.14)]:
 q=[x for x in r if a<float(x['t_s'])<b]; z=[x for x in d if a<float(x['t_s'])<b]
 print(a,b,{k:tuple(round(v,2) for v in (min(float(x[k]) for x in q),s.mean(float(x[k]) for x in q),max(float(x[k]) for x in q))) for k in ['vin_mv','iin_ma','duty']},'decisions',z[0]['decisions'],z[-1]['decisions'],'tracking',sum(x['pi_tracking']=='True' for x in z),len(z))
print('first decisions',[(x['t_s'],x['target_mv']) for x in d if x['updated']=='True'][:20])
fig,axs=plt.subplots(4,1,sharex=True,figsize=(12,10))
t=[float(x['t_s']) for x in r]
for ax,ks in zip(axs,[['vin_mv','vout_mv'],['iin_ma','iout_ma'],['duty'],[]]):
 for k in ks: ax.plot(t,[float(x[k])/(1000 if k!='duty' else 10) for x in r],label=k,linewidth=.6)
 ax.grid();
axs[0].plot([float(x['t_s']) for x in d],[float(x['target_mv'])/1000 for x in d],label='target',linewidth=1)
axs[3].plot([float(x['t_s']) for x in d],[float(x['decisions']) for x in d],label='P&O decisions')
for ax in axs: ax.legend()
fig.tight_layout(); fig.savefig('tmp/latest_capture_review.png')

