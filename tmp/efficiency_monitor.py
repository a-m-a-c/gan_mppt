import sys,json,statistics
from pathlib import Path
p=Path(sys.argv[1])
with (p/'measure.csv').open('rb') as f:
 f.seek(0,2);n=f.tell();f.seek(max(0,n-200000));lines=f.read().decode().splitlines()[1:]
rows=[r.split(',') for r in lines if len(r.split(','))==20 and r.split(',')[14]=='True']
if rows:
 print(json.dumps({'last_s':rows[-1][0],'rows':len(rows),'vin_v_min_mean_max':[fn([float(r[5])/1000 for r in rows]) for fn in [min,statistics.mean,max]],'iin_a_min_mean_max':[fn([float(r[6])/1000 for r in rows]) for fn in [min,statistics.mean,max]],'last_switching':rows[-1][15],'last_fault':rows[-1][16]}))
else:print('No recent valid rows')

