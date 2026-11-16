import csv, json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
folder=Path('captures/measure_effiency/300kHz/staircase/20261107-104750-347580_measure_pi_response')
run=json.loads((folder/'run.json').read_text())
start=run['profile']['profile_start_s']+300
end=run['stop_requested_s']
points=[]
with (folder/'measure.csv').open(newline='') as stream:
    for r in csv.DictReader(stream):
        t=float(r['t_host_s'])
        if not start <= t < end: continue
        if not (r['valid']=='True' and r['switching']=='True' and r['fault']=='False' and r['restore_failed']=='False' and r['channel']=='A'): continue
        v,i,vo,io=(float(r[k])/1000 for k in ('vin_mv','iin_ma','vout_mv','iout_ma'))
        pin=v*i
        if pin>0: points.append((pin,100*vo*io/pin))
p=np.asarray(points)
with (folder/'comparison/conversion_efficiency.csv').open(newline='') as stream:
    averages=list(csv.DictReader(stream))
fig,ax=plt.subplots(figsize=(11,5.5),layout='constrained')
ax.scatter(p[:,0],p[:,1],s=1,alpha=.10,color='#4686b5',edgecolors='none',label=f'Raw samples ({len(p):,})')
ax.plot([float(r['mean_pin_w']) for r in averages],[float(r['efficiency_pct']) for r in averages],color='#a83d24',lw=1.5,label='1 s averages after 1 s settling')
ax.axhline(100,color='#777777',lw=.8,ls='--')
ax.set(xlabel='Input power (W)',ylabel='Measured conversion efficiency (%)',title='300 kHz, PI target 27 V - unfiltered sweep',xlim=(0,np.ceil(p[:,0].max()/10)*10))
ax.grid(alpha=.2)
ax.legend(loc='lower right',markerscale=5)
fig.supxlabel('All valid switching samples during the sweep, including step transitions; warm-up excluded.\nNo smoothing, outlier rejection or downsampling. Sensor calibration uncertainty not established.',fontsize=9)
output=folder/'comparison/conversion_efficiency_raw.png'
fig.savefig(output,dpi=180)
print(json.dumps({'path':str(output),'samples':len(p),'efficiency_min_max':p[:,1][[np.argmin(p[:,1]),np.argmax(p[:,1])]].tolist()}))
