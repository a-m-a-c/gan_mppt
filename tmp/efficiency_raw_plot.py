import csv,json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
p=Path('captures/measure_effiency/300kHz/continuous/20261107-095250-460885_measure_mppt_profile')
a=np.load('tmp/efficiency_raw.npy')
with (p/'comparison/conversion_efficiency.csv').open() as f:
 rows=[r for r in csv.DictReader(f) if float(r['mean_pin_w'])>=25]
b=np.array([[float(r['mean_pin_w']),float(r['efficiency_pct']),float(r['mean_pin_w'])-float(r['mean_pout_w'])] for r in rows])
plt.rcParams.update({'font.family':'Arial','font.size':9,'axes.labelsize':10})
fig,axs=plt.subplots(1,2,figsize=(22/2.54,11/2.54))
fig.subplots_adjust(left=.08,right=.98,bottom=.24,top=.81,wspace=.28)
for ax,col,color,label in zip(axs,[1,2],['#168b87','#b86632'],['Measured efficiency (%)','Measured power loss (W)']):
 ax.scatter(a[:,0],a[:,col],s=.3,c='#7c8b9a',alpha=.06,linewidths=0,rasterized=True)
 ax.plot(b[:,0],b[:,col],color='white',lw=3)
 ax.plot(b[:,0],b[:,col],color=color,lw=1.5)
 ax.set(xlabel='PV input power (W)',ylabel=label,xlim=(25,210))
 ax.set_xticks([25,50,100,150,200]);ax.grid(alpha=.2);ax.set_axisbelow(True)
axs[0].set_ylim(82,118);axs[1].set_ylim(-12,15)
axs[0].axhline(100,color='#444444',lw=.6,alpha=.6)
axs[1].axhline(0,color='#444444',lw=.6,alpha=.6)
fig.suptitle('300 kHz: raw measurements versus five-second averages',fontsize=12,fontweight='bold',y=.96)
fig.text(.5,.87,f'{len(a):,} raw samples; {len(b)} averaged points; warm-up and input power below 25 W excluded',ha='center',fontsize=8)
fig.legend(handles=[Line2D([],[],marker='.',linestyle='None',color='#7c8b9a',label='Raw samples'),Line2D([],[],color='#168b87',label='5 s efficiency'),Line2D([],[],color='#b86632',label='5 s power loss')],loc='lower center',bbox_to_anchor=(.5,.08),ncol=3,frameon=False,fontsize=9)
fig.text(.5,.03,'Raw: 100 × Pout / Pin and Pin - Pout per record. Averages: ratio/difference of mean powers.',ha='center',fontsize=8)
out=Path('tools/poster_plots/output/02_conversion_efficiency_raw_comparison.png')
fig.savefig(out,dpi=300,facecolor='white');plt.close(fig)
print(out)

