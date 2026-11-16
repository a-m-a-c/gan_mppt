import csv,json,sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
p=Path(sys.argv[1])
run=json.loads((p/'run.json').read_text())
with (p/'measure_mppt.csv').open() as f: rows=list(csv.DictReader(f))
t=np.array([float(r['t_s']) for r in rows])
decisions=np.array([int(r['decisions']) for r in rows])
ref=np.array([float(r['input_target_mv'])/1000 for r in rows])
power=np.array([float(r['power_mw'])/1000 for r in rows])
cv=np.array([r['cv_phase']=='True' for r in rows])
entry=run['cv_entry_s']
fig,axs=plt.subplots(3,1,figsize=(12,9),sharex=True,layout='constrained')
for ax,y,label in zip(axs,[ref,power,decisions],['P&O input reference (V)','Measured input power (W)','P&O update count']):
    ax.plot(t,y,lw=.8)
    ax.axvline(entry,color='green',ls='--',label=f"CV entry (margin {run.get('cv_entry_margin_mv', 0)} mV)")
    ax.axvspan(entry,t[-1],color='green',alpha=.08)
    ax.set_ylabel(label);ax.grid(alpha=.25)
axs[0].legend()
axs[-1].set_xlabel('MCU capture time (s)')
fig.suptitle('Measured-Vin seeding and explicit MPPT-to-CV handover\nP&O searches before CV and freezes during voltage regulation')
fig.savefig(p/'mppt_activity.png',dpi=150)
report=dict(cv_entry_s=entry,po_updates_at_cv=int(decisions[cv][0]),
    po_updates_final=int(decisions[-1]),po_frozen_in_cv=bool(np.all(decisions[cv]==decisions[cv][0])),
    pre_cv_reference_range_v=[float(ref[(t>5)&~cv].min()),float(ref[(t>5)&~cv].max())],
    post_cv_reference_range_v=[float(ref[cv].min()),float(ref[cv].max())],
    phase_entries=int(np.count_nonzero(cv[1:]&~cv[:-1])),
    note='Active P&O and handover demonstrated; absolute MPP efficiency requires an independent source curve.')
(p/'mppt_activity.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
