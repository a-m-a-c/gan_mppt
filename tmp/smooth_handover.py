import csv
import json
from collections import deque
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

import sys
p = Path(sys.argv[1])
target = json.loads((p/'run.json').read_text())['target_mv']/1000
out = p / 'moving_average_5'
out.mkdir(exist_ok=True)
signals = ['vin_mv', 'iin_ma', 'vout_mv', 'iout_ma', 'duty']
bins = {}
window = deque()
count = 0
cv_time = None
last = None

with (p/'measure.csv').open(newline='') as source, (out/'measure.csv').open('w', newline='') as dest:
    reader = csv.DictReader(source)
    writer = csv.DictWriter(dest, fieldnames=reader.fieldnames)
    writer.writeheader()

    def emit(index):
        global count, cv_time
        r = dict(window[index])
        neighbors = list(window)[max(0,index-2):index+3]
        if r['valid'] == 'True':
            for key in signals:
                r[key] = f'{sum(float(n[key]) for n in neighbors)/len(neighbors):.6f}'
        writer.writerow(r)
        count += 1
        if r['valid'] != 'True' or r['switching'] != 'True':
            return
        t = float(r['t_s'])
        phase = bool(int(r['flags']) & 32768)
        if phase and cv_time is None:
            cv_time = t
        x = np.array([float(r['vout_mv'])/1000, float(r['vin_mv'])/1000,
                      float(r['iout_ma'])/1000, float(r['duty'])/10, float(phase)])
        k = int(t*10)
        if k not in bins:
            bins[k] = [x.copy(), x.copy(), x.copy(), 1]
        else:
            b = bins[k]
            b[0] = np.minimum(b[0], x)
            b[1] = np.maximum(b[1], x)
            b[2] += x
            b[3] += 1

    def flush():
        for idx in range(len(window)-pending, len(window)):
            emit(idx)
        window.clear()

    pending = 0
    for r in reader:
        boundary = last is not None and (int(r['sequence_gap']) != 0 or
            float(r['t_s'])-float(last['t_s']) > .01 or
            any(r[k] != last[k] for k in ['valid','switching','channel']))
        if boundary:
            flush()
            pending = 0
        window.append(r)
        pending += 1
        if len(window) >= 3:
            emit(len(window)-3)
            pending -= 1
        if len(window) == 5:
            window.popleft()
        last = r
    flush()

keys = sorted(bins)
t = np.array(keys)/10
lo = np.array([bins[k][0] for k in keys])
hi = np.array([bins[k][1] for k in keys])
mean = np.array([bins[k][2]/bins[k][3] for k in keys])
fig, axs = plt.subplots(5,1,figsize=(12,12),sharex=True,layout='constrained')
for j,(ax,label) in enumerate(zip(axs,['Output (V)','Input (V)','Output current (A)','Duty (%)','CV phase'])):
    ax.fill_between(t,lo[:,j],hi[:,j],alpha=.3)
    ax.plot(t,mean[:,j],lw=.8)
    ax.set_ylabel(label)
    ax.grid(alpha=.25)
    ax.axvline(cv_time,color='green',ls='--')
axs[0].axhline(target,color='orange',ls='--')
axs[-1].set_xlabel('MCU seconds from capture start')
axs[-1].set_yticks([0,1])
fig.suptitle(f'{target:g} V MPPT/CV charge: centered five-sample moving average\n100 ms mean and min/max envelope of filtered signals; phase unchanged')
fig.savefig(out/'transition.png',dpi=150)
axs[-1].set_xlim(10,t[-1])
axs[0].set_ylim(lo[t>=10,0].min()-.05,target+.1)
fig.savefig(out/'charging.png',dpi=150)
axs[-1].set_xlim(cv_time-30,t[-1])
axs[0].set_ylim(lo[t>=cv_time-30,0].min()-.05,target+.1)
fig.savefig(out/'transition_zoom.png',dpi=150)
plt.close(fig)
(out/'filter.json').write_text(json.dumps(dict(source='../measure.csv',samples=5,
    alignment='centered',signals=signals,rows=count,edge_policy='available samples within segment',
    segment_breaks='sequence gaps, >10 ms gaps, validity/switching/channel changes',
    plots='100 ms mean and min/max of five-sample filtered signals',raw_preserved=True),indent=2))
print(count, out)
