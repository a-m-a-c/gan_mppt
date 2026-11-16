import csv
import numpy as np
import json
from pathlib import Path

root=Path('captures/solar-best-off/20261107-142753-868030_shading')
r=list(csv.DictReader((root/'telemetry.csv').open()))
t=np.array([float(x['host_s']) for x in r])
windows={'a':(95,105),'b':(65,75),'c':(58,66),'d':(75,84),'e':(78,90)}
results=[]
for ch,(lo,hi) in windows.items():
    pre='' if ch=='a' else ch+'_'
    p=np.array([float(x[pre+'vin_mv'])*float(x[pre+'iin_ma'])/1e6 for x in r])
    ix=np.where((t>=lo)&(t<=hi)&np.r_[False,np.diff(p)!=0])[0]
    edge=ix[np.argmax(p[ix]-p[ix-1])]
    low=float(np.median(p[(t>=t[edge]-1)&(t<t[edge]-.5)]))
    high=float(np.median(p[(t>=t[edge]+.5)&(t<t[edge]+1.5)]))
    changes=np.where(np.r_[True,np.diff(p)!=0])[0]
    tt=t[changes]; pp=p[changes]
    l10=low+.1*(high-low); l90=low+.9*(high-low)
    j90=np.where((tt>=t[edge]-.5)&(tt<t[edge]+1)&(pp>=l90))[0][0]
    j10=np.where((np.arange(len(tt))<j90)&(pp<=l10))[0][-1]+1
    def crossing(j, level):
        return float(tt[j-1]+(tt[j]-tt[j-1])*(level-pp[j-1])/(pp[j]-pp[j-1]))
    t10=crossing(j10,l10); t90=crossing(j90,l90)
    results.append(dict(channel=ch.upper(),low_w=low,high_w=high,t10_s=t10,t90_s=t90,rise_s=t90-t10))
print(json.dumps(results,indent=2))
(root/'shading_rise_review.json').write_text(json.dumps(dict(
    method='Final recovery edge: low median 1..0.5 s before largest upward step; high median 0.5..1.5 s after. Last 10% upward crossing before first 90% crossing near edge; linear interpolation between changed power readings.',
    limitation='40 ms averaged telemetry; manual shade removal time unrecorded. Not a controller-only response measurement.',
    channels=results),indent=2)+'\n')


