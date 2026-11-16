import csv
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

folder = Path(sys.argv[1])
run = json.loads((folder / 'run.json').read_text())
with (folder / 'measure.csv').open() as handle:
    rows = [r for r in csv.DictReader(handle) if r['valid'] == 'True' and r['switching'] == 'True']
with (folder / 'profile.csv').open() as handle:
    steps = list(csv.DictReader(handle))
origin = run['profile']['profile_start_s']
t = np.array([float(r['t_host_s']) - origin for r in rows])
edges = np.array([float(r['command_start_s']) - origin for r in steps])
values = [np.array([float(r[key]) / scale for r in rows]) for key, scale in
          [('vout_mv', 1000), ('vin_mv', 1000), ('iin_ma', 1000), ('duty', 10)]]
labels = ['INA output (V)', 'Input voltage (V)', 'Input current (A)', 'Duty (%)']
target = run['target_mv'] / 1000
status = 'completed' if run['complete'] else 'fault / incomplete'

def draw(ax, which, mask):
    ax.plot(t[mask], values[which][mask], linewidth=.65)
    if which == 0:
        ax.axhline(target, color='orange', linestyle='--', label=f'{target:g} V target')
    for edge in edges[1:]:
        ax.axvline(edge, color='gray', linestyle='--', linewidth=.8)
    ax.set_ylabel(labels[which])
    ax.grid(alpha=.25)

fig, axes = plt.subplots(5, 1, figsize=(11, 10), sharex=True, layout='constrained')
mask = t >= 10  # Separate startup from disturbance response.
source_times = list(edges) + [float(run['profile']['output_off_s']) - origin]
axes[0].step(source_times, [float(s['requested_current_a']) for s in steps] + [0], where='post')
axes[0].set_ylabel('PSU limit (A)'); axes[0].grid(alpha=.25)
for k, ax in enumerate(axes[1:]):
    draw(ax, k, mask)
axes[1].legend()
axes[-1].set_xlim(10, t[-1] + .5)
axes[-1].set_xlabel('Seconds from PSU profile start (host time)')
fig.suptitle(f'CV disturbance response: {status}\nStartup excluded; dashed lines are source command times')
fig.savefig(folder / 'cv_response.png', dpi=160)
plt.close(fig)

fig, axes = plt.subplots(4, 2, figsize=(12, 9), layout='constrained')
for col, edge in enumerate(edges[1:]):
    mask = (t >= edge - 1) & (t <= edge + 2)
    for k in range(4):
        draw(axes[k, col], k, mask)
        axes[k, col].set_xlim(edge - 1, min(t[-1], edge + 2))
    axes[0, col].set_title(f'{steps[col]["requested_current_a"]} A to {steps[col+1]["requested_current_a"]} A')
    axes[-1, col].set_xlabel('Seconds from PSU profile start')
fig.suptitle('Raw INA samples around each source step (host-aligned, not scope timing)')
fig.savefig(folder / 'cv_steps.png', dpi=160)
plt.close(fig)

summary = {'complete': run['complete'], 'source_command_seconds': edges.tolist(), 'windows': []}
for n, step in enumerate(steps):
    end = edges[n+1] if n+1 < len(edges) else t[-1]
    start = max(edges[n] + 1, end - 3)
    mask = (t >= start) & (t < end)
    if not mask.any():
        continue
    summary['windows'].append({'source_limit_a': float(step['requested_current_a']),
        'start_s': start, 'end_s': end, 'output_mean_v': float(values[0][mask].mean()),
        'output_min_v': float(values[0][mask].min()), 'output_max_v': float(values[0][mask].max()),
        'input_mean_v': float(values[1][mask].mean()), 'duty_mean_percent': float(values[3][mask].mean())})
mask = t >= edges[-1]
summary['return_output_peak_v'] = float(values[0][mask].max())
summary['return_input_peak_a'] = float(values[2][mask].max())
(folder / 'cv_review.json').write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps(summary, indent=2))
