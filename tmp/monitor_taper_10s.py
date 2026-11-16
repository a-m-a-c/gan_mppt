import csv,json,sys
from pathlib import Path
p=Path(sys.argv[1])
def tail(name):
 with (p/name).open('rb') as f:
  head=f.readline().decode().strip().split(',')
  f.seek(0,2);size=f.tell();f.seek(max(0,size-2000000));data=f.read(2000000).decode(errors='replace')
 rows=list(csv.DictReader(data.splitlines()[1:-1],fieldnames=head))
 return [r for r in rows if len(r)==len(head) and all(v is not None for v in r.values())]
r=tail('measure.csv')
end=float(r[-1]['t_s'])
v=[x for x in r if x['valid']=='True' and x['switching']=='True' and float(x['t_s'])>=end-10]
if v:
 last=v[-1]
 print(json.dumps(dict(t_s=last['t_s'],vout_v=sum(float(x['vout_mv']) for x in v)/len(v)/1000,vin_v=sum(float(x['vin_mv']) for x in v)/len(v)/1000,iin_a=sum(float(x['iin_ma']) for x in v)/len(v)/1000,iout_a=sum(float(x['iout_ma']) for x in v)/len(v)/1000,duty=last['duty'],flags=last['flags'],errors=last['errors'],dropped=last['dropped'])))
d=tail('measure_mppt.csv')
if d:print('diagnostic',json.dumps({k:d[-1].get(k) for k in ['t_s','decisions','input_target_mv','cv_phase','input_limited','current_backoff']}))
