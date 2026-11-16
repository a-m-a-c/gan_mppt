"""Five-panel sunlight capture: partial I-V sweep, then actual auto MPPT. No PSU or scope."""
import argparse
import csv
from datetime import datetime
import json
import math
from pathlib import Path
import struct
import time

import serial
import console

ROOT = Path(__file__).resolve().parents[1]
PHASES = ['idle','baseline','sweep','recovery','auto','done','fault','cancelled']
FIELDS = ['host_s','mcu_s','phase','done_mask','limited_mask','running_mask'] + list(console.STREAM_NAMES)


def configuration(min_v, sweep_s, run_s):
    if (not math.isfinite(min_v) or not 2 <= min_v <= 30.5 or
            abs(min_v*1000-round(min_v*1000)) > 1e-6 or
            not 30 <= sweep_s <= 120 or not 1 <= run_s <= 600):
        raise ValueError('Use 2..30.5 V in whole mV, sweep 30..120 s, run 1..600 s')
    return struct.pack('<HHH', round(min_v*1000), sweep_s, run_s)


def capture(port, folder, min_v, sweep_s, run_s, *, channel_mask=31, on_row=None):
    payload = configuration(min_v,sweep_s,run_s)
    if not 1 <= channel_mask <= 31: raise ValueError("Invalid channel mask")
    if channel_mask != 31: payload += bytes([channel_mask])
    folder = Path(folder)
    folder.mkdir(parents=True,exist_ok=False)
    summary = dict(complete=False,port=port,sweep_min_v=min_v,sweep_seconds=sweep_s,
                   run_seconds=run_s,controller='actual mode_auto',kp=.001,ki=.15,
                   telemetry_period_ms=40,po_minimum_period_ms=100,
                   frequency_note='Existing PWM frequency retained; firmware default 300 kHz',
                   sampling_note='Ordered console snapshots; 5 ms stream repeats 40 ms averaged sensor data',
                   shutdown_confirmed=False,channel_mask=channel_mask)
    parser, sets = console.StreamParser(), console.StreamSet()
    pending = None
    started = time.monotonic()
    acknowledged = False
    terminal = None
    last_phase = None
    latest_status = None
    rows = 0
    requested_stop = False
    with (folder/'telemetry.csv').open('w',newline='') as handle, (folder/'serial.bin').open('wb') as raw:
        writer = csv.DictWriter(handle,FIELDS)
        writer.writeheader()

        def receive(link, save=True):
            nonlocal pending, latest_status, rows, terminal, acknowledged, last_phase, requested_stop
            data = link.read(max(1,min(link.in_waiting,65536)))
            raw.write(data)
            now = time.monotonic()-started
            for name,value in parser.feed(data):
                if name == 'solar_status':
                    latest_status = value
                    phase = value & 255
                    if save and pending is not None and phase < len(PHASES):
                        if 1 <= phase <= 4 or phase == 6:
                            acknowledged = True
                        if acknowledged:
                            row = dict(host_s=now,mcu_s=(value>>32)/1000,phase=PHASES[phase],
                                       done_mask=(value>>8)&31,limited_mask=(value>>16)&31,
                                       running_mask=(value>>24)&31,**pending)
                            writer.writerow(row);rows+=1
                            if row['running_mask'] & ~channel_mask:
                                raise RuntimeError('Unexpected channel running outside selected mask')
                            if on_row is not None and phase < 5 and not requested_stop and on_row(row):
                                requested_stop=True
                                link.write(console.encode(console.OPCODES['stop']))
                            if phase != last_phase:
                                print(f"Phase: {PHASES[phase]} ({row['mcu_s']:.1f} s)",flush=True)
                                last_phase = phase
                            if phase >= 5:
                                terminal = phase
                    pending = None
                else:
                    snapshot = sets.feed(name,value)
                    if snapshot is not None: pending = snapshot
            handle.flush()
            return bool(data)

        try:
            with serial.Serial(port,console.BAUD,timeout=.05,write_timeout=1) as link:
                sent = False
                try:
                    link.write(console.encode(console.OPCODES['stop']))
                    until = time.monotonic()+.5
                    while time.monotonic()<until: receive(link,False)
                    if latest_status is None:
                        raise RuntimeError('Solar status packet missing; flash the new firmware first')
                    link.reset_input_buffer()
                    parser.buf.clear();sets.pending={};pending=None
                    started = time.monotonic()
                    link.write(console.encode(console.OPCODES['solar_five' if channel_mask == 31 else 'solar_selected'],payload));sent=True
                    fresh = started
                    while terminal is None:
                        if receive(link): fresh=time.monotonic()
                        elapsed=time.monotonic()-started
                        if not acknowledged and elapsed>3:
                            raise TimeoutError('Solar mode was not acknowledged within 3 s')
                        if time.monotonic()-fresh>2:
                            raise TimeoutError('MCU telemetry stopped')
                        if elapsed>sweep_s+run_s+12:
                            raise TimeoutError('Firmware completion timeout')
                    summary['complete'] = (terminal == 7 and requested_stop) if on_row is not None else terminal == 5
                    if not summary['complete']: summary['error'] = f'Firmware ended in {PHASES[terminal]}'
                finally:
                    link.write(console.encode(console.OPCODES['stop']))
                    deadline=time.monotonic()+2
                    # Wait for a terminal phase with all five PWM-running bits clear.
                    while sent and time.monotonic()<deadline:
                        receive(link)
                        if latest_status is not None and (latest_status&255)>=5 and not ((latest_status>>24)&31):
                            summary['shutdown_confirmed']=True
                            break
        except BaseException as error:
            summary['complete']=False
            summary['error']=f'{type(error).__name__}: {error}'
            summary['interrupted']=isinstance(error,KeyboardInterrupt)
        finally:
            summary.update(samples=rows,parser_resyncs=parser.resyncs)
            if not summary['shutdown_confirmed']: summary['complete']=False
            (folder/'run.json').write_text(json.dumps(summary,indent=2)+'\n')
    return summary


def plot(folder, trim_end_seconds=0, trim_start_seconds=0):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    folder=Path(folder)
    with (folder/'telemetry.csv').open() as stream: rows=list(csv.DictReader(stream))
    if not np.isfinite(trim_end_seconds) or trim_end_seconds < 0:
        raise ValueError('trim_end_seconds must be finite and nonnegative')
    if not np.isfinite(trim_start_seconds) or trim_start_seconds < 0:
        raise ValueError('trim_start_seconds must be finite and nonnegative')
    auto_times=[float(r['mcu_s']) for r in rows if r['phase']=='auto']
    auto_origin=min(auto_times) if auto_times else None
    cutoff=None
    start_cutoff=None
    if trim_end_seconds or trim_start_seconds:
        if not auto_times or max(auto_times)-min(auto_times) <= trim_end_seconds+trim_start_seconds:
            raise ValueError('Trim would remove the entire auto phase')
        cutoff=max(auto_times)-trim_end_seconds
        start_cutoff=auto_origin+trim_start_seconds
        rows=[r for r in rows if r['phase']!='auto' or start_cutoff <= float(r['mcu_s']) <= cutoff]
    summary=json.loads((folder/'run.json').read_text())
    colors=plt.get_cmap('tab10').colors
    fig_iv,ax_iv=plt.subplots(figsize=(9,5),layout='constrained')
    fig_pv,ax_pv=plt.subplots(figsize=(9,5),layout='constrained')
    fig_t,axes=plt.subplots(3,1,figsize=(11,9),sharex=True,layout='constrained')
    fig_active,active_axes=plt.subplots(5,2,figsize=(12,15),layout="constrained")
    reports={}
    for i,(ch,names) in enumerate(console.CHANNEL_FIELDS.items()):
        vin,iin,_,_,duty=names
        sweep=[];auto=[];was_sweeping=False;last_sweep=-1;last_auto=-1
        for r in rows:
            if not r[vin] or not r[iin]: continue
            bit=1<<i;t=float(r['mcu_s']);v=float(r[vin])/1000;a=float(r[iin])/1000
            active=int(r['running_mask'])&bit
            ongoing=r['phase']=='sweep' and active and not (int(r['done_mask'])&bit)
            endpoint=r['phase']=='sweep' and was_sweeping and not ongoing
            if (ongoing and t-last_sweep>=.039) or endpoint:
                sweep.append((t,v,a,v*a));last_sweep=t
            was_sweeping=ongoing
            if r['phase']=='auto' and t-last_auto>=.039:
                auto.append((t,v,a,v*a,bool(active)));last_auto=t
        active_points=[r for r in auto if r[4]]
        color=colors[i];label=f'Channel {ch.upper()}'
        if sweep:
            p=np.array(sweep)
            ax_iv.plot(p[:,1],p[:,2],color=color,label=f'{label} sweep',lw=1.2)
            ax_pv.plot(p[:,1],p[:,3],color=color,label=f'{label} sweep',lw=1.2)
            for ax,column in zip(active_axes[i],[2,3]):
                ax.plot(p[:,1],p[:,column],color=color,lw=1.4,label='I-V sweep' if column==2 else 'P-V sweep')
            peak=p[np.argmax(p[:,3])]
            ax_pv.scatter(peak[1],peak[3],color=color,marker='*',s=85)
        if active_points:
            p=np.array(active_points)
            for ax,column in [(ax_iv,2),(ax_pv,3)]:
                ax.scatter(p[:,1],p[:,column],s=10,alpha=.4,color=color,
                           edgecolors='none',label=f'{label} active',zorder=3)
        if auto:
            p=np.array(auto);t=p[:,0]-auto_origin
            for ax,column in zip(axes,[1,2,3]):ax.plot(t,p[:,column],label=label,color=color,lw=1)
        for ax,column,ylabel in zip(active_axes[i],[2,3],['Input current (A)','Input power (W)']):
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
        reports[ch.upper()]=dict(active_points=len(active_points),sweep_points=len(sweep),minimum_swept_v=min((r[1] for r in sweep),default=None),
            sampled_peak_w=max((r[3] for r in sweep),default=None),
            lower_target_not_reached=not sweep or min(r[1] for r in sweep)>summary['sweep_min_v']+.1,
            auto_switching_observed=any(r[4] for r in auto))
        with (folder/f'channel_{ch}_iv.csv').open('w',newline='') as f:
            w=csv.writer(f);w.writerow(['mcu_s','vin_v','iin_a','pin_w']);w.writerows(sweep)
    suffix='' if summary['complete'] else ' - PARTIAL'
    for fig,ax,title,ylabel,name in [(fig_iv,ax_iv,'Five-panel I-V sweeps and active MPPT region','Input current (A)','solar_iv.png'),
                                    (fig_pv,ax_pv,'Five-panel P-V sweeps and active MPPT region','Input power (W)','solar_pv.png')]:
        ax.set(title=title+suffix,xlabel='Input voltage (V)',ylabel=ylabel)
        ax.grid(alpha=.25);ax.legend(ncol=2,fontsize=8)
        fig.supxlabel('Lines: preceding sweep. Dots: switching auto samples, including acquisition transients. Sunlight may change.',fontsize=8)
        fig.savefig(folder/name,dpi=180);plt.close(fig)
    fig_active.suptitle('Auto MPPT operating region over partial I-V and P-V sweeps'+suffix,fontsize=14)
    fig_active.supxlabel('Dots: all switching samples during auto, including acquisition transients. Curves: preceding sweep; sunlight may change.',fontsize=9)
    fig_active.savefig(folder/'solar_active_region.png',dpi=180);plt.close(fig_active)
    for ax,label in zip(axes,['Input voltage (V)','Input current (A)','Input power (W)']):
        ax.set_ylabel(label);ax.grid(alpha=.25)
    axes[0].legend(ncol=5,fontsize=9)
    axes[0].set_title('Five channels operating in auto MPPT'+suffix)
    axes[-1].set_xlabel('Time since auto phase began (s)')
    fig_t.savefig(folder/'solar_mppt.png',dpi=180);plt.close(fig_t)
    (folder/'channels.json').write_text(json.dumps(reports,indent=2)+'\n')
    (folder/'plot_processing.json').write_text(json.dumps(dict(
        trim_start_seconds=trim_start_seconds, trim_end_seconds=trim_end_seconds,
        auto_start_cutoff_mcu_s=start_cutoff, auto_cutoff_mcu_s=cutoff,
        note='Auto-phase samples outside trim window excluded from plots and derived channel CSVs; raw capture unchanged.'
        if trim_end_seconds or trim_start_seconds else 'Full capture plotted.'),indent=2)+'\n')
    return reports


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port',required=True)
    p.add_argument('--sweep-min-v',type=float,default=10)
    p.add_argument('--sweep-seconds',type=int,default=30)
    p.add_argument('--run-seconds',type=int,default=60)
    p.add_argument('--output',type=Path,default=ROOT/'captures/solar_five')
    a=p.parse_args()
    try: configuration(a.sweep_min_v,a.sweep_seconds,a.run_seconds)
    except ValueError as error:p.error(str(error))
    folder=a.output/(datetime.now().astimezone().strftime('%Y%m%d-%H%M%S-%f')+'_solar_five')
    print(f'Measurement folder: {folder}',flush=True)
    result=capture(a.port,folder,a.sweep_min_v,a.sweep_seconds,a.run_seconds)
    print(f"Complete: {result['complete']}; all-channel shutdown confirmed: {result['shutdown_confirmed']}")
    if 'error' in result: print(result['error'])
    if result['samples']:
        reports=plot(folder)
        for ch,r in reports.items():print(f"{ch}: {r['sweep_points']} sweep points; minimum {r['minimum_swept_v']} V; auto switching {r['auto_switching_observed']}")
    print(f'Saved: {folder}')
    return int(not result['complete'])

if __name__=='__main__':raise SystemExit(main())
