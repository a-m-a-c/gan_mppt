from pathlib import Path
p=Path('firmware/Src/app/modes/mode_solar_five.c');s=p.read_text().replace('minimum_mv = 12000U','minimum_mv = 10000U');p.write_text(s)
p=Path('tools/measure_solar_five.py');s=p.read_text().replace("'--sweep-min-v',type=float,default=12","'--sweep-min-v',type=float,default=10")
s=s.replace('    reports={}\n','    fig_active,active_axes=plt.subplots(5,2,figsize=(12,15),layout="constrained")\n    reports={}\n')
s=s.replace("        color=colors[i];label=f'Channel {ch.upper()}'","        active_points=[r for r in auto if r[4]]\n        color=colors[i];label=f'Channel {ch.upper()}'")
s=s.replace("            peak=p[np.argmax(p[:,3])]","            for ax,column in zip(active_axes[i],[2,3]):\n                ax.plot(p[:,1],p[:,column],color=color,lw=1.4,label='I-V sweep' if column==2 else 'P-V sweep')\n            peak=p[np.argmax(p[:,3])]")
s=s.replace("        reports[ch.upper()]=dict(","""        for ax,column,ylabel in zip(active_axes[i],[2,3],['Input current (A)','Input power (W)']):
            if active_points:
                p=np.array(active_points)
                ax.scatter(p[:,1],p[:,column],s=9,alpha=.35,color='#d14919',edgecolors='none',label='Auto MPPT operating points')
            else:
                ax.text(.5,.5,'No active MPPT samples',transform=ax.transAxes,ha='center')
            ax.set(title=label,xlabel='Input voltage (V)',ylabel=ylabel)
            ax.grid(alpha=.25)
            if i==0: ax.legend(fontsize=8)
        with (folder/f'channel_{ch}_active.csv').open('w',newline='') as f:
            w=csv.writer(f);w.writerow(['mcu_s','vin_v','iin_a','pin_w']);w.writerows(r[:4] for r in active_points)
        reports[ch.upper()]=dict(active_points=len(active_points),""")
s=s.replace("    for ax,label in zip(axes,", "    fig_active.suptitle('Auto MPPT operating region over partial I-V and P-V sweeps'+suffix,fontsize=14)\n    fig_active.supxlabel('Dots: all switching samples during auto, including acquisition transients. Curves: preceding sweep; sunlight may change.',fontsize=9)\n    fig_active.savefig(folder/'solar_active_region.png',dpi=180);plt.close(fig_active)\n    for ax,label in zip(axes,")
p.write_text(s)
p=Path('tools/README.md');s=p.read_text().replace('--sweep-min-v 12','--sweep-min-v 10').replace('reaches 12 V','reaches 10 V').replace('reach 12 V','reach 10 V').replace('- solar_mppt.png:','- solar_active_region.png: per-channel I-V and P-V sweep curves with auto switching points overlaid.\n- channel_a_active.csv through channel_e_active.csv: plotted auto operating points.\n- solar_mppt.png:');p.write_text(s)
p=Path('tools/tests/test_solar_five.py');s=p.read_text().replace('limited_mask=0,running_mask=31)','limited_mask=0,running_mask=0 if phase==\'auto\' and k<3 else 31)');s=s.replace("self.assertTrue((p/'solar_iv.png').exists());", "self.assertTrue(all(r['active_points']==17 for r in reports.values()))\n   self.assertTrue((p/'solar_active_region.png').exists())\n   self.assertTrue((p/'solar_iv.png').exists());");p.write_text(s)
