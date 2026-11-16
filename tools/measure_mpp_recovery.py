"""Channel-A I-V sweep and prompted shade/unshade MPPT recovery capture."""
import argparse
import csv
from datetime import datetime
import json
from pathlib import Path
from queue import Queue, Empty
from threading import Thread

import measure_solar_five as solar


class RecoverySequence:
    def __init__(self, baseline=10, shaded=30, recovery=30, prompt=None):
        self.durations = dict(baseline=baseline,shaded=shaded,recovery=recovery)
        self.events=[]
        self.stage='waiting_auto'
        self.start=None
        self.auto_start=None
        self.answers=Queue()
        self.prompt=prompt or self.ask
        self.completed=False

    def ask(self, text):
        def reader():
            try:
                input(text+'\n')
                self.answers.put(None)
            except BaseException as error:
                self.answers.put(error)
        Thread(target=reader,daemon=True).start()

    def transition(self, stage, row):
        self.stage=stage;self.start=float(row['mcu_s'])
        self.events.append(dict(event=stage,mcu_s=self.start,host_s=float(row['host_s'])))

    def sample(self,row):
        if row['phase']!='auto':return False
        now=float(row['mcu_s'])
        if self.auto_start is None:self.auto_start=now
        if self.stage=='waiting_auto':
            if row['running_mask']&1:
                self.transition('baseline',row)
                print('Recording 10 seconds unshaded. Leave the panel uncovered.',flush=True)
            elif now-self.auto_start>10:raise TimeoutError('Channel A did not start switching')
        elif self.stage in ('shade_prompt','unshade_prompt'):
            try:answer=self.answers.get_nowait()
            except Empty:
                if now-self.start>60:raise TimeoutError('No confirmation within 60 s; stopping')
                return False
            if answer is not None:raise RuntimeError(f'Terminal input failed: {answer}')
            stage='shaded' if self.stage=='shade_prompt' else 'recovery'
            self.transition(stage,row)
            print(f'Recording {self.durations[stage]:g} seconds: {stage}.',flush=True)
        elif self.stage in self.durations and now-self.start>=self.durations[self.stage]:
            if self.stage=='baseline':
                self.transition('shade_prompt',row)
                self.prompt('SHADE channel A now, then press Enter. Recording continues.')
            elif self.stage=='shaded':
                self.transition('unshade_prompt',row)
                self.prompt('UNSHADE channel A now, then press Enter. Recording continues.')
            else:
                self.transition('completed',row);self.completed=True
                return True
        return False


def capture_recovery(port, folder, *, min_v=10, sweep_seconds=30):
    sequence=RecoverySequence()
    print('Leave channel A UNSHADED for the sweep and baseline. Channels B-E stay off.',flush=True)
    try:
        # 10+30+30 s recording + two <=60 s prompts + startup fits in 240 s auto timeout.
        result=solar.capture(port,folder,min_v,sweep_seconds,240,channel_mask=1,on_row=sequence.sample)
        result['complete']=result['complete'] and sequence.completed
        result['test']='channel_a_mpp_recovery'
        (Path(folder)/'run.json').write_text(json.dumps(result,indent=2)+'\n')
        return result
    finally:
        if Path(folder).exists():
            (Path(folder)/'events.json').write_text(json.dumps(dict(events=sequence.events,
                note='Shade/unshade markers are Enter confirmations, not measured physical shade times; prompt intervals remain in raw telemetry.',
                baseline_seconds=10,shaded_seconds=30,recovery_seconds=30,prompt_timeout_seconds=60),indent=2)+'\n')


def plot_recovery(folder):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    folder=Path(folder)
    with (folder/'telemetry.csv').open() as f:rows=list(csv.DictReader(f))
    metadata=json.loads((folder/'events.json').read_text())
    events={r['event']:float(r['mcu_s']) for r in metadata['events']}
    run=json.loads((folder/'run.json').read_text())
    stages=[('baseline','shade_prompt','Unshaded baseline','#1779b0'),
            ('shaded','unshade_prompt','Shaded','#d96b22'),
            ('recovery','completed','Unshaded recovery','#24954c')]
    def classify(t):
        for start,end,label,color in stages:
            if start in events and events[start]<=t<events.get(end,float('inf')):
                return start
        return 'prompt_or_startup'
    sweep=[];groups={s[0]:[] for s in stages};auto=[];last_sweep=last_auto=-1;was_sweeping=False
    for row in rows:
        if not row['vin_mv'] or not row['iin_ma']:continue
        t=float(row['mcu_s']);v=float(row['vin_mv'])/1000;i=float(row['iin_ma'])/1000
        running=bool(int(row['running_mask'])&1)
        ongoing=row['phase']=='sweep' and running and not (int(row['done_mask'])&1)
        endpoint=row['phase']=='sweep' and was_sweeping and not ongoing
        if (ongoing and t-last_sweep>=.039) or endpoint:
            sweep.append((t,v,i,v*i));last_sweep=t
        was_sweeping=ongoing
        if row['phase']=='auto' and t-last_auto>=.039:
            stage=classify(t);point=(t,v,i,v*i)
            auto.append((*point,stage,running));last_auto=t
            if running and stage in groups:groups[stage].append(point)
    suffix='' if run['complete'] else ' - PARTIAL'
    fig,axes=plt.subplots(1,2,figsize=(12,5),layout='constrained')
    for ax,col,ylabel in zip(axes,[2,3],['Input current (A)','Input power (W)']):
        if sweep:ax.plot([p[1] for p in sweep],[p[col] for p in sweep],color='#555555',lw=1.5,label='Initial unshaded sweep')
        for name,_,label,color in stages:
            points=groups[name]
            if points:ax.scatter([p[1] for p in points],[p[col] for p in points],s=10,alpha=.35,color=color,edgecolors='none',label=label)
        ax.set(xlabel='Input voltage (V)',ylabel=ylabel);ax.grid(alpha=.25);ax.legend(fontsize=8)
    fig.suptitle('Channel A: shade/unshade recovery on I-V and P-V curves'+suffix)
    fig.supxlabel('Initial curve is unshaded; shaded operation has a different curve. Prompt intervals omitted from colored overlays.',fontsize=9)
    fig.savefig(folder/'recovery_iv_pv.png',dpi=180);plt.close(fig)
    fig,axes=plt.subplots(3,1,figsize=(11,9),sharex=True,layout='constrained')
    origin=events.get('baseline',auto[0][0] if auto else 0)
    for ax,col,label in zip(axes,[1,2,3],['Input voltage (V)','Input current (A)','Input power (W)']):
        ax.plot([p[0]-origin for p in auto],[p[col] for p in auto],color='#444444',lw=.9)
        for name,_,stage_label,color in stages:
            points=[p for p in auto if p[4]==name]
            if points:ax.plot([p[0]-origin for p in points],[p[col] for p in points],color=color,lw=1.1,label=stage_label)
        for name,text in [('shaded','Shade confirmed'),('recovery','Unshade confirmed')]:
            if name in events:
                x=events[name]-origin;ax.axvline(x,color='#555555',ls='--',lw=.8)
                if ax is axes[0]:ax.text(x,1.02,text,transform=ax.get_xaxis_transform(),fontsize=8,ha='center')
        ax.set_ylabel(label);ax.grid(alpha=.25)
    axes[0].legend(fontsize=8,loc='best');axes[-1].set_xlabel('Time from unshaded baseline (s)')
    fig.suptitle('Channel A MPPT recovery'+suffix)
    fig.supxlabel('Markers record Enter confirmations. Gray intervals include manual shading/unshading and startup.',fontsize=9)
    fig.savefig(folder/'recovery_timeseries.png',dpi=180);plt.close(fig)
    with (folder/'recovery_points.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['mcu_s','vin_v','iin_a','pin_w','stage','switching']);w.writerows(auto)
    with (folder/'initial_iv.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['mcu_s','vin_v','iin_a','pin_w']);w.writerows(sweep)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port',required=True)
    p.add_argument('--sweep-min-v',type=float,default=10)
    p.add_argument('--sweep-seconds',type=int,default=30)
    p.add_argument('--output',type=Path,default=solar.ROOT/'captures/mpp_recovery')
    a=p.parse_args()
    try:solar.configuration(a.sweep_min_v,a.sweep_seconds,240)
    except ValueError as error:p.error(str(error))
    folder=a.output/(datetime.now().astimezone().strftime('%Y%m%d-%H%M%S-%f')+'_mpp_recovery')
    print(f'Measurement folder: {folder}',flush=True)
    result=capture_recovery(a.port,folder,min_v=a.sweep_min_v,sweep_seconds=a.sweep_seconds)
    print(f"Complete: {result['complete']}; all-channel shutdown confirmed: {result['shutdown_confirmed']}")
    if 'error' in result:print(result['error'])
    if result['samples']:plot_recovery(folder)
    print(f'Saved: {folder}')
    return int(not result['complete'])

if __name__=='__main__':raise SystemExit(main())
