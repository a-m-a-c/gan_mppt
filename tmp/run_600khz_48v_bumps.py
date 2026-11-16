import sys,json,hashlib,csv
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import measure_mppt_cv as cv
from current_profile import CurrentStep
from sps5162x import SPS5162X

profiles={
 '8_to_6_to_8A': ([(0,8),(15,6),(20,8)],40),
 '8_to_2_to_8A': ([(0,8),(15,2),(20,8)],40),
 '8_to_4_to_8A': ([(0,8),(15,4),(20,8)],40),
 'staircase_1_to_8A': ([(20*i,i+1) for i in range(8)],20),
}
label=sys.argv[1]
points,hold=profiles[label]
reference=cv.CvReference(48.0)
with SPS5162X.open(max_current_a=8,max_voltage_v=35) as supply:
 result=cv.runner.capture(supply,'COM6',[CurrentStep(t,a) for t,a in points],
  output_dir=Path('captures/cv_test/600kHz_48p0V_bumps')/label, voltage_limit_v=35,final_hold_s=hold,
  capture_command='mppt_cv',command_queue=reference.queue,startup_ready=reference.ready,
  on_measurement_sample=reference.sample,on_diagnostic=reference.diagnostic,make_plots=False)
 reading=supply.readback()
 print('Shutdown readback:',reading,flush=True)
 result['independent_output_off_confirmed']=not reading.output_enabled
result.update(label=label,target_mv=48000,feedback='channel A INA output voltage',kp=.002,ki=.30,
 input_kp=.004,input_ki=.60,pwm_frequency_hz=600000,cv_entry_margin_mv=0,feedforward_filter_samples=5,
 feedforward='clamp(1000*(1-Vin/Vtarget),0,700) + PI correction',
 duty_selection='input PI before CV; minimum of output CV plus feedforward and input PI in CV',
 switching_observed=reference.switching,
 firmware_elf_sha256=hashlib.sha256(Path('firmware/build/Release/gan_mppt_firmware.elf').read_bytes()).hexdigest())
result['complete']=result['complete'] and reference.switching
folder=Path(result['folder'])
(folder/'run.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:result.get(k) for k in ['folder','complete','data_quality','output_off_confirmed']},indent=2),flush=True)
# Plot raw feedback with controller selection on the shared host timeline.
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
with (folder/'measure.csv').open() as f:
 rows=[r for r in csv.DictReader(f) if r['valid']=='True' and r['switching']=='True']
with (folder/'measure_mppt.csv').open() as f: diag=list(csv.DictReader(f))
with (folder/'profile.csv').open() as f: source=list(csv.DictReader(f))
origin=result['profile'].get('profile_start_s',0)
t=np.array([float(r['t_host_s'])-origin for r in rows])
fig,axs=plt.subplots(7,1,figsize=(12,12),sharex=True,layout='constrained')
ends=[float(r['command_start_s'])-origin for r in source]
finish=result['profile'].get('output_off_s',origin)-origin
axs[0].step(ends+[finish],[float(r['requested_current_a']) for r in source]+[0],where='post')
axs[0].set_ylabel('PSU limit (A)')
series={}
for ax,key,scale,title in zip(axs[1:6],['vout_mv','vin_mv','iin_ma','iout_ma','duty'],[1000,1000,1000,1000,10],['Output (V)','Input (V)','Input (A)','Output (A)','Duty (%)']):
 y=np.array([float(r[key])/scale for r in rows]);series[key]=y
 ax.plot(t,y,lw=.6);ax.set_ylabel(title)
axs[1].axhline(48.0,color='orange',ls='--')

axs[6].step([float(r['t_host_s'])-origin for r in diag],[r['cv_phase']=='True' for r in diag],where='post')
axs[6].set_ylabel('CV phase');axs[6].set_yticks([0,1]);axs[6].set_xlabel('Seconds from PSU profile start (host alignment)')
for ax in axs:
 ax.grid(alpha=.25)
 for edge in ends[1:]:ax.axvline(edge,color='grey',ls='--',lw=.7)
fig.suptitle(label+' | 48.0 V CV | 600 kHz | '+('complete' if result['complete'] else 'incomplete'))
fig.savefig(folder/'response.png',dpi=140)
axs[-1].set_xlim(10,max(11,finish))
visible=series['vout_mv'][t>=10]
if len(visible): axs[1].set_ylim(min(48.0,float(visible.min()))-.05,max(48.0,float(visible.max()))+.05)
fig.savefig(folder/'response_zoom.png',dpi=140)
fig.savefig(folder/'response_zoom.pdf')
plt.close(fig)
summary=[]
for i,row in enumerate(source):
 end=ends[i+1] if i+1<len(ends) else finish
 mask=(t>=ends[i])&(t<end)
 tail=(t>=max(ends[i],end-3))&(t<end)
 if not mask.any():continue
 summary.append(dict(current_limit_a=float(row['requested_current_a']),start_s=ends[i],end_s=end,
  vout_min_v=float(series['vout_mv'][mask].min()),vout_max_v=float(series['vout_mv'][mask].max()),
  final3s_vout_mean_v=float(series['vout_mv'][tail].mean()) if tail.any() else None,
  vin_min_v=float(series['vin_mv'][mask].min()),max_duty_percent=float(series['duty'][mask].max()),
  input_limiting_records=sum(r['input_limited']=='True' and ends[i]<=float(r['t_host_s'])-origin<end for r in diag)))
(folder/'review.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2),flush=True)
raise SystemExit(0 if result['complete'] and result['independent_output_off_confirmed'] else 1)


