"""Capture or replay conversion efficiency; capture requires firmware flashed at the labelled frequency."""
import argparse
import csv
import json
import math
from pathlib import Path
import numpy as np
from measure_5_common import ROOT, profile, read
import measure_mppt_profile as runner
from sps5162x import SPS5162X
from current_profile import CurrentStep, ramp_steps
from measure_pi_response import TargetSequence


def plot(folder, kind, frequency):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    run=json.loads((folder/"run.json").read_text())
    origin=run["profile"]["profile_start_s"]
    metadata_path=folder/"efficiency_capture.json"
    metadata=json.loads(metadata_path.read_text()) if metadata_path.exists() else {}
    warmup=metadata.get("warmup_seconds",0)
    fixed_vin=metadata.get("fixed_vin_v")
    skipped_windows=[]
    if fixed_vin is not None:
        events=read(folder/"profile.csv")
        windows=[]
        sweep_events=events[1:] if warmup else events
        for event in sweep_events:
            index=events.index(event)
            start=float(event["setpoint_verified_s"])+metadata["settle_seconds"]
            end=start+metadata["average_seconds"]
            limit=(float(events[index+1]["command_start_s"]) if index+1<len(events)
                   else run.get("stop_requested_s",run["profile"].get("output_off_s",0)))
            if end<=limit:
                windows.append((start,end))
            else:
                skipped_windows.append(float(event["requested_current_a"]))
    elif kind=="continuous":
        # Warm-up runs sweep down directly from 8 A; exclude the entire warm-up.
        sweep_origin=origin+warmup
        windows=[(sweep_origin+t,sweep_origin+t+5) for t in range(0 if warmup else 5,600,5)]
    else:
        events=read(folder/"profile.csv")
        ends=[float(r["command_start_s"]) for r in events[1:]]+[origin+480]
        windows=[(end-6,end-1) for end in ends]
    totals=np.zeros((len(windows),3))
    operating=np.zeros((len(windows),3))
    index=0
    with (folder/"measure.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            t=float(r["t_host_s"])
            while index<len(windows) and t>=windows[index][1]: index+=1
            if index==len(windows): break
            if t<windows[index][0]: continue
            if not (r["valid"]=="True" and r["switching"]=="True" and r["fault"]=="False"
                    and r["restore_failed"]=="False" and r["channel"]=="A"):continue
            v,i,vo,io=[float(r[k])/1000 for k in ("vin_mv","iin_ma","vout_mv","iout_ma")]
            totals[index]+=[1,v*i,vo*io]
            operating[index,0]+=v
            operating[index,1]+=i
            if fixed_vin is not None:
                operating[index,2]=max(operating[index,2],abs(v-fixed_vin))
    rows=[]
    for (start,end),(n,pi,po),(v,i,error) in zip(windows,totals,operating):
        if n and pi>0: rows.append([start,end,pi/n,po/n,100*po/pi,int(n),v/n,i/n,error])
    if not rows: raise ValueError("No valid efficiency windows; raw data retained")
    out=folder/"comparison";out.mkdir(exist_ok=True)
    with (out/"conversion_efficiency.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(["start_host_s","end_host_s","mean_pin_w","mean_pout_w","efficiency_pct","samples",
                                   "mean_vin_v","mean_iin_a","peak_target_error_v"]);w.writerows(rows)
    fig,ax=plt.subplots(figsize=(9,5),layout="constrained")
    ax.plot([r[2] for r in rows],[r[4] for r in rows],"o-",color="#168b87",ms=3,lw=1.4)
    ax.set(xlabel="Input power (W)",ylabel="Measured conversion efficiency (%)",
           title=f"Conversion efficiency - {frequency:g} kHz - {kind}"+(" - PARTIAL" if not run["complete"] else ""),
           xlim=(0,max(210,math.ceil(max(r[2] for r in rows)/10)*10)))
    ax.set_ylim(min(80,min(r[4] for r in rows)-1),max(100,max(r[4] for r in rows)+.2))
    ax.grid(alpha=.25)
    method=("5 s bins; first 5 s and final hold excluded." if kind=="continuous" else
            "5 s windows ending 1 s before each step.")
    if warmup:
        method=f"5 s bins over 600 s, 8 to 0.5 A sweep; {warmup:g} s warm-up excluded."
    if fixed_vin is not None:
        method=(f"PI target {fixed_vin:g} V; {metadata['settle_seconds']:g} s settling then "
                f"{metadata['average_seconds']:g} s averaging per step; warm-up excluded.")
    fig.supxlabel("Ratio of mean output to mean input power. "+method+"\nFrequency is a supplied firmware label, not telemetry readback. Sensor calibration uncertainty not established.",fontsize=8)
    fig.savefig(out/"conversion_efficiency.png",dpi=180)
    plt.close(fig)
    peak=max(rows,key=lambda r:r[4])
    (out/"conversion_efficiency.json").write_text(json.dumps(dict(kind=kind,frequency_khz=frequency,
        warmup_seconds=warmup,
        fixed_vin_v=fixed_vin,skipped_incomplete_windows_a=skipped_windows,
        frequency_provenance="User-supplied flashed firmware label; not read back",method=method,
        data_quality=run.get("data_quality"),complete=run["complete"],peak_efficiency_pct=peak[4],peak_input_w=peak[2]),indent=2))
    print(f"Saved: {out/'conversion_efficiency.png'}; peak {peak[4]:.3f}% at {peak[2]:.2f} W")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    m=p.add_mutually_exclusive_group(required=True);m.add_argument("--port");m.add_argument("--replay",type=Path)
    p.add_argument("--kind",choices=["continuous","staircase"],required=True)
    p.add_argument("--frequency-khz",type=int,choices=[300,600],default=300)
    p.add_argument("--resource")
    p.add_argument("--fixed-vin",type=float,help="PI-only input voltage target in V; requires 300 kHz staircase firmware")
    p.add_argument("--step-a",type=float,default=.1)
    p.add_argument("--settle-seconds",type=float,default=1)
    p.add_argument("--average-seconds",type=float,default=1)
    p.add_argument("--warmup-seconds",type=float,default=0,
                   help="Hold 8 A before a 600 s descending 8 to 0.5 A continuous sweep")
    p.add_argument("--output",type=Path,default=ROOT/"captures/measure_effiency")
    a=p.parse_args()
    # 2900 + 600 s sweep + 2 s baseline + 2 s tail + 15 s margin < 3600 s cap.
    if not math.isfinite(a.warmup_seconds) or not 0 <= a.warmup_seconds <= 2900:
        p.error("--warmup-seconds must be finite and between 0 and 2900 (one-hour capture limit)")
    if a.warmup_seconds and ((a.kind!="continuous" and a.fixed_vin is None) or a.replay is not None):
        p.error("--warmup-seconds requires continuous capture; replay reads saved warm-up metadata")
    if a.replay is not None and a.fixed_vin is not None:
        p.error("Replay reads the saved fixed-voltage configuration; omit --fixed-vin")
    try:
        folder=a.replay
        if folder is None:
            steps,hold=profile(a.kind)
            options={}
            if a.fixed_vin is not None:
                if a.kind!="staircase" or a.frequency_khz!=300:
                    raise ValueError("--fixed-vin requires --kind staircase --frequency-khz 300")
                if (not all(math.isfinite(x) for x in (a.fixed_vin,a.step_a,a.settle_seconds,a.average_seconds))
                        or not 2<=a.fixed_vin<=30.5 or a.step_a<=0
                        or abs(a.step_a*1000-round(a.step_a*1000))>1e-6
                        or a.settle_seconds<1 or a.average_seconds<=0):
                    raise ValueError("Use target 2..30.5 V, positive step in whole mA, settling >=1 s and averaging >0 s")
                step_ma=round(a.step_a*1000)
                if 7500%step_ma:
                    raise ValueError("--step-a must divide the 8 to 0.5 A span exactly")
                # Reserve 0.5 s per step for VISA verification and scheduling overhead.
                hold=a.settle_seconds+a.average_seconds+.5
                levels=list(range(8000,499,-step_ma))
                if a.warmup_seconds+len(levels)*hold+30>600:
                    raise ValueError("Warm-up, steps and 30 s startup margin must fit the 600 s firmware timeout")
                steps=([CurrentStep(0,8)] if a.warmup_seconds else [])
                steps += [CurrentStep(a.warmup_seconds+i*hold,ma/1000) for i,ma in enumerate(levels)]
                # Single acknowledged reference; profile timing owns completion, not target-hold timing.
                sequence=TargetSequence([a.fixed_vin],1,efficiency=True)
                options=dict(capture_command="efficiency",command_queue=sequence.queue,
                             on_measurement_sample=sequence.sample,on_diagnostic=sequence.diagnostic,
                             startup_ready=sequence.ready,
                             # Target +3 V for startup; cap at 32 V for >=3 V below the 35 V guard.
                             voltage_limit_v=min(32,a.fixed_vin+3))
                print(f"Efficiency mode (25 Hz, sensor averaged), {a.fixed_vin:g} V, 300 kHz: warm-up {a.warmup_seconds:g} s, "
                      f"then {len(levels)} descending steps ({hold:g} s each)",flush=True)
                print(f"PSU voltage compliance: {options['voltage_limit_v']:g} V",flush=True)
            elif a.warmup_seconds:
                # 7.5 A / 600 s = 12.5 mA/s; 0.5 s command spacing.
                steps=[CurrentStep(0,8)]+[CurrentStep(a.warmup_seconds+s.time_s,s.current_a)
                                          for s in ramp_steps(8,.5,600,.5)]
                hold=0
                print(f"Warm-up: 8 A for {a.warmup_seconds:g} s; then 8 -> 0.5 A over 600 s",flush=True)
            with SPS5162X.open(a.resource) as supply:
                result=runner.capture(supply,a.port,steps,output_dir=a.output/f"{a.frequency_khz}kHz"/a.kind,
                                      final_hold_s=hold,make_plots=False,**options)
            folder=Path(result["folder"])
            (folder/"efficiency_capture.json").write_text(json.dumps(dict(kind=a.kind,frequency_khz=a.frequency_khz,
                warmup_seconds=a.warmup_seconds,
                sweep_duration_seconds=(len(levels)*hold if a.fixed_vin is not None else
                                        600 if a.kind=="continuous" else 480),
                sensor_adc_config="0xBB6A" if a.fixed_vin is not None else "0xB000",
                sample_period_ms=40 if a.fixed_vin is not None else None,
                fixed_vin_v=a.fixed_vin,step_a=a.step_a if a.fixed_vin is not None else None,
                settle_seconds=a.settle_seconds,average_seconds=a.average_seconds,
                profile_duration_seconds=steps[-1].time_s+hold,
                sweep_direction="descending" if a.warmup_seconds or a.fixed_vin is not None else "ascending",
                frequency_provenance="Expected flashed firmware; not read back"),indent=2))
            print(f"Complete: {result['complete']}; supply OFF confirmed: {result['output_off_confirmed']}")
            if not result['complete']:
                print(f"Capture error: {result.get('error','Incomplete capture')}")
                if result.get('uart_error'):
                    print(f"MCU: {result['uart_error']}")
                if not result.get('active_samples',0):
                    print("No PWM switching samples; efficiency plot skipped. Raw data retained.")
                    return 1
        plot(folder,a.kind,a.frequency_khz)
        return int(not json.loads((folder/"run.json").read_text())["complete"])
    except Exception as error:
        print(f"Efficiency capture failed: {error}");return 1

if __name__=="__main__":raise SystemExit(main())
