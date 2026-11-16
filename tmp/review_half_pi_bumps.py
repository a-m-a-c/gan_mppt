import csv,json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
root=Path('captures/cv_test/filtered_pi_tuning')
fig,axs=plt.subplots(3,2,figsize=(12,9),sharex=True,layout='constrained')
results=[]
for label in ['previous_full_pi_45p5V','ma5_half_pi','ma5_half_pi_46V_settled']:
    folders=sorted((Path('captures/cv_test/feedforward_filter_test/ma5') if label=='previous_full_pi_45p5V' else root/label).glob('*/run.json'))
    if not folders:continue
    p=folders[-1].parent
    target=json.loads(folders[-1].read_text())['target_mv']/1000
    with (p/'measure.csv').open() as f:
        rows=[r for r in csv.DictReader(f) if r['valid']=='True' and r['switching']=='True']
    with (p/'profile.csv').open() as f:steps=list(csv.DictReader(f))
    t=np.array([float(r['t_host_s']) for r in rows])
    y=np.array([[float(r[k])*s for k,s in [('vout_mv',.001),('vin_mv',.001),('duty',.1)]] for r in rows])
    stats=dict(label=label,steps=[])
    for col,step in enumerate(steps[1:]):
        edge=float(step['command_start_s']);relative=t-edge
        active=(relative>=0)&(relative<3)
        stats['steps'].append(dict(to_a=float(step['requested_current_a']),command_host_s=edge,
            pre_vout_mean=float(y[(relative>=-1)&(relative<0),0].mean()),
            first_3s_min_vout=float(y[active,0].min()),first_3s_max_vout=float(y[active,0].max())))
        edges=np.arange(-1,3.001,.005)
        indices=np.searchsorted(relative,edges)
        means=np.array([y[a:b].mean(axis=0) if b>a else [np.nan]*3 for a,b in zip(indices[:-1],indices[1:])])
        means[:,0]-=target
        for j in range(3):axs[j,col].plot(edges[:-1]+.0025,means[:,j],label=label,lw=.8)
    results.append(stats)
for col,title in enumerate(['4 A to 2 A','2 A to 4 A']):
    axs[0,col].set_title(title)
    axs[0,col].axhline(0,color='grey',ls='--')
    axs[2,col].set_xlabel('Seconds relative to PSU command (host clock)')
    for j,label in enumerate(['Output error (V)','Input (V)','Duty (%)']):
        axs[j,col].set_ylabel(label);axs[j,col].grid(alpha=.25);axs[j,col].axvline(0,color='grey',ls=':')
axs[0,0].legend()
fig.suptitle('Filtered output PI tuning: 4-2-4 A comparison\n5 ms display means; metrics use all raw samples; battery state changes between runs')
fig.savefig(root/'bump_comparison.png',dpi=150)
(root/'bump_comparison.json').write_text(json.dumps(results,indent=2))
print(json.dumps(results,indent=2))
