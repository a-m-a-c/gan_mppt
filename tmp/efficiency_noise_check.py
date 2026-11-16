exec(open('tmp/efficiency_staircase_raw.py',encoding='utf-8-sig').read().split('points=[]')[0])
w=list(csv.DictReader((folder/'comparison/conversion_efficiency.csv').open()))
windows=[(float(r['start_host_s']),float(r['end_host_s'])) for r in w]
groups=[[],[]];j=0
with (folder/'measure.csv').open() as f:
 for r in csv.DictReader(f):
  t=float(r['t_host_s'])
  if not start<=t<end or r['switching']!='True' or r['valid']!='True':continue
  while j<len(windows) and t>=windows[j][1]:j+=1
  inside=j<len(windows) and windows[j][0]<=t<windows[j][1]
  v,i,vo,io=(float(r[k])/1000 for k in ('vin_mv','iin_ma','vout_mv','iout_ma'))
  if v*i>0:groups[int(inside)].append([100*vo*io/(v*i),v,i,io,int(r['duty'])])
for name,g in zip(['outside settled windows','settled windows'],groups):
 a=np.array(g); print(name,len(a),'eff percentiles',np.percentile(a[:,0],[0,1,5,50,95,99,100]),'outside 90..105%',np.mean((a[:,0]<90)|(a[:,0]>105))*100)
