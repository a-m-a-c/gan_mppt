import csv,json,sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
p=Path(sys.argv[1]);run=json.loads((p/'run.json').read_text())
bins={};cv_time=None;last_t=None;max_output=0;min_input=1000;post_peak=0;phase_changes=[];previous=False;count=0
with (p/'measure.csv').open() as f:
 for r in csv.DictReader(f):
  if r['valid']!='True' or r['switching']!='True':continue
  t=float(r['t_s']);v=float(r['vout_mv'])/1000;vin=float(r['vin_mv'])/1000;i=float(r['iout_ma'])/1000;d=float(r['duty'])/10;phase=bool(int(r['flags'])&32768)
  count+=1;last_t=t;max_output=max(max_output,v);min_input=min(min_input,vin)
  if phase != previous:phase_changes.append({'t_s':t,'phase':'CV' if phase else 'MPPT'});previous=phase
  if phase and cv_time is None:cv_time=t
  if cv_time is not None:post_peak=max(post_peak,v)
  k=int(t*10);x=np.array([v,vin,i,d,float(phase)])
  if k not in bins:bins[k]=[x.copy(),x.copy(),x.copy(),1]
  else:
   b=bins[k];b[0]=np.minimum(b[0],x);b[1]=np.maximum(b[1],x);b[2]+=x;b[3]+=1
keys=sorted(bins);t=np.array(keys)/10;lo=np.array([bins[k][0] for k in keys]);hi=np.array([bins[k][1] for k in keys]);mean=np.array([bins[k][2]/bins[k][3] for k in keys])
fig,axs=plt.subplots(5,1,figsize=(12,12),sharex=True,layout='constrained')
for j,(ax,label) in enumerate(zip(axs,['Output (V)','Input (V)','Output current (A)','Duty (%)','CV phase'])):
 ax.fill_between(t,lo[:,j],hi[:,j],alpha=.3);ax.plot(t,mean[:,j],lw=.8);ax.set_ylabel(label);ax.grid(alpha=.25)
 if cv_time is not None:ax.axvline(cv_time,color='green',ls='--')
target=run["target_mv"]/1000
axs[0].axhline(target,color='orange',ls='--');axs[0].axhline(target-1,color='grey',ls=':');axs[-1].set_xlabel('MCU seconds from capture start');axs[-1].set_yticks([0,1]);fig.suptitle(f'{target:g} V MPPT/CV transition | 35 V / {run['current_limit_a']:g} A PSU\n100 ms mean and min/max envelope; all raw samples retained')
fig.savefig(p/'transition.png',dpi=150)
steady=t>=10
if steady.any():
 axs[0].set_ylim(min(target-0.05,float(lo[steady,0].min()))-.05,max(target+.05,float(hi[steady,0].max()))+.05)
 axs[-1].set_xlim(10,last_t)
 fig.savefig(p/'charging.png',dpi=150)
if cv_time is not None:
 axs[-1].set_xlim(max(0,cv_time-30),last_t);axs[0].set_ylim(float(lo[t>=cv_time-30,0].min())-.05,max(target+.05,post_peak+.05));fig.savefig(p/'transition_zoom.png',dpi=150)
plt.close(fig)
summary=dict(active_samples=count,first_cv_s=cv_time,last_switching_s=last_t,seconds_after_cv=None if cv_time is None else last_t-cv_time,max_output_v=max_output,min_input_v=min_input,post_cv_peak_v=post_peak if cv_time else None,phase_changes=phase_changes,complete=run['complete'])
(p/'review.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
