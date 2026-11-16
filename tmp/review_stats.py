exec(open('tmp/review_latest.py').read().split('fig,axs')[0])
for a,b in [(6,7),(10,11),(15,16),(20,21)]:
 q=[x for x in r if a<float(x['t_s'])<b]; z=[x for x in d if a<float(x['t_s'])<b]; u=[x for x in z if x['updated']=='True']
 pw=[float(x['vin_mv'])*float(x['iin_ma'])/1e6 for x in q]
 err=[abs(float(x['error_mv'])) for x in z]
 delta=[abs(float(y['power_mw'])-float(x['power_mw']))/1000 for x,y in zip(u,u[1:])]
 print('window',a,b,'power mean/stdev',s.mean(pw),s.stdev(pw),'abs voltage error median/max',s.median(err),max(err),'decisions',len(u),'median comparison delta W',s.median(delta))
u=[x for x in d if x['updated']=='True']; dt=[float(y['t_s'])-float(x['t_s']) for x,y in zip(u,u[1:])]; print('decision interval min/median/max',min(dt),s.median(dt),max(dt))
print('raw max gap',max(float(y['t_s'])-float(x['t_s']) for x,y in zip(r,r[1:])))
