import csv,json

from pathlib import Path

import numpy as np

from scipy.signal import welch,detrend,coherence

import matplotlib

matplotlib.use('Agg')

import matplotlib.pyplot as plt

root=Path('captures/cv_test/filtered_pi_tuning');labels=['previous_full_pi_45p5V','ma5_half_pi','ma5_half_pi_46V_settled'];results=[];data=[]

for label in labels:

 folders=sorted((Path('captures/cv_test/feedforward_filter_test/ma5') if label=='previous_full_pi_45p5V' else root/label).glob('*_measure_mppt_cv'))

 if not folders:continue

 p=folders[-1]

 if not (p/'run.json').exists():continue

 run=json.loads((p/'run.json').read_text())

 with (p/'measure.csv').open() as f:

  rows=[r for r in csv.DictReader(f) if r['valid']=='True' and r['switching']=='True' and 30<=float(r['t_s'])<=85]

 t=np.array([float(r['t_s']) for r in rows]);grid=np.arange(30,85,.001)

 vals={k:np.array([float(r[k])*scale for r in rows]) for k,scale in [('vout_mv',.001),('vin_mv',.001),('iout_ma',.001),('duty',.1)]}

 stats=dict(label=label,target_mv=run['target_mv'],folder=str(p),kp=run['kp'],ki=run['ki'],feedforward_filter=run['feedforward_filter'],data_quality=run['data_quality'],cv_fraction=float(np.mean([bool(int(r['flags'])&32768) for r in rows])),gaps=sum(int(r['sequence_gap']) for r in rows),signals={})

 stats['duty_changes_per_s']=float(np.count_nonzero(np.diff(vals['duty']))/(t[-1]-t[0]))
 stats['duty_total_variation_pp_per_s']=float(np.abs(np.diff(vals['duty'])).sum()/(t[-1]-t[0]))
 interp={k:np.interp(grid,t,v) for k,v in vals.items()}

 spec={}

 for key,y in interp.items():

  f,psd=welch(y,fs=1000,nperseg=8192,detrend='linear');spec[key]=(f,psd)

  band=(f>=.2)&(f<=100);idx=np.flatnonzero(band)[np.argmax(psd[band])]

  rms={str(lo)+'-'+str(hi):float(np.sqrt(np.trapezoid(psd[(f>=lo)&(f<=hi)],f[(f>=lo)&(f<=hi)]))) for lo,hi in [(.2,5),(5,100),(.2,100)]}

  stats['signals'][key]=dict(mean=float(vals[key].mean()),linear_detrended_std=float(detrend(vals[key]).std()),p01_p99_span=float(np.quantile(detrend(vals[key]),.99)-np.quantile(detrend(vals[key]),.01)),band_rms=rms,strongest_bin_hz=float(f[idx]))

 f,c=coherence(interp['vout_mv'],interp['duty'],fs=1000,nperseg=8192,detrend='linear')

 stats['voltage_duty_coherence_at_voltage_peak']=float(c[np.argmin(abs(f-stats['signals']['vout_mv']['strongest_bin_hz']))])

 results.append(stats);data.append((label,t,vals,spec))

(root/'comparison.json').write_text(json.dumps(results,indent=2)+'\n')

fig,axs=plt.subplots(4,1,figsize=(12,12),layout='constrained')

for label,t,v,sp in data:

 edges=np.arange(30,85.001,.1); bins=np.digitize(t,edges)-1
 target=next(r['target_mv'] for r in results if r['label']==label)/1000
 means=[v['vout_mv'][bins==i].mean()-target if np.any(bins==i) else np.nan for i in range(len(edges)-1)]
 axs[0].plot(edges[:-1]+.05,means,lw=1,alpha=.8,label=label)

 for ax,k in zip(axs[1:],['vout_mv','iout_ma','duty']):

  f,p=sp[k];m=(f>=.2)&(f<=100);ax.loglog(f[m],p[m],label=label)

axs[0].set_ylabel('Output error (V), 100 ms mean');axs[0].set_xlabel('MCU capture time (s)');axs[0].legend()

for ax,y in zip(axs[1:],['Voltage PSD (V²/Hz)','Output current PSD (A²/Hz)','Duty PSD (%²/Hz)']):ax.set_ylabel(y);ax.set_xlabel('Frequency (Hz)')

for ax in axs:ax.grid(alpha=.25)

fig.suptitle('Filtered output PI tuning: 45.5 and 46 V, 35 V / 4 A PSU, 4-2-4 A bump at 15/20 s\n30–85 s windows, 1 kHz interpolation, Welch spectra; battery state may drift')

fig.savefig(root/'comparison.png',dpi=150);plt.close(fig)

for r in results:

 print(r['label'],'Iout',round(r['signals']['iout_ma']['mean'],3),'CVfraction',r['cv_fraction'])

 for key in ['vout_mv','iout_ma','duty']:print(key,r['signals'][key])

