"""Record all five panels in normal auto mode, without a sweep, PSU or scope."""
import argparse
import csv
from datetime import datetime
import json
import math
from pathlib import Path
import time

import serial
import console

ROOT = Path(__file__).resolve().parents[1]


def capture(port, folder, duration_seconds):
    if not math.isfinite(duration_seconds) or duration_seconds <= 0:
        raise ValueError('Duration must be positive and finite')
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    result = dict(complete=False, duration_seconds=duration_seconds, port=port,
                  controller='actual mode_auto, all five channels', samples=0,
                  stop_command_sent=False, shutdown_confirmed=False,
                  sampling_note='Host timestamps; ordered snapshots repeat averaged sensor readings. Irradiance is not measured.')
    parser, sets = console.StreamParser(), console.StreamSet()
    started = time.monotonic()
    try:
        with (folder/'telemetry.csv').open('w', newline='') as f, (folder/'serial.bin').open('wb') as raw:
            writer = csv.DictWriter(f, ['host_s', *console.STREAM_NAMES])
            writer.writeheader()
            with serial.Serial(port, console.BAUD, timeout=.05, write_timeout=1) as link:
                try:
                    link.write(console.encode(console.OPCODES['stop']))
                    time.sleep(.2)
                    link.reset_input_buffer()
                    link.write(console.encode(console.OPCODES['auto']))
                    started = fresh = last_flush = time.monotonic()
                    next_progress = 10
                    print('Recording all five channels in auto; Ctrl+C stops and saves.', flush=True)
                    while time.monotonic()-started < duration_seconds:
                        data = link.read(max(1, min(link.in_waiting, 65536)))
                        now = time.monotonic()
                        raw.write(data)
                        for name, value in parser.feed(data):
                            row = sets.feed(name, value)
                            if row is not None:
                                fresh = now
                                writer.writerow(dict(host_s=now-started, **row))
                                result['samples'] += 1
                        if now-fresh > 2:
                            raise TimeoutError('No complete telemetry snapshots for 2 seconds')
                        if now-last_flush >= 1:
                            f.flush(); raw.flush(); last_flush = now
                        if now-started >= next_progress:
                            print(f'{now-started:.0f}/{duration_seconds:g} s; {result["samples"]} snapshots', flush=True)
                            next_progress += 10
                    result['complete'] = True
                finally:
                    # Ordinary auto has no STOP acknowledgement or PWM-running status.
                    link.write(console.encode(console.OPCODES['stop']))
                    link.flush()
                    result['stop_command_sent'] = True
    except (Exception, KeyboardInterrupt) as error:
        result.update(complete=False, error=f'{type(error).__name__}: {error}',
                      interrupted=isinstance(error, KeyboardInterrupt))
    finally:
        result.update(elapsed_seconds=time.monotonic()-started, parser_resyncs=parser.resyncs)
        (folder/'run.json').write_text(json.dumps(result, indent=2)+'\n')
    return result


def plot(folder):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    folder = Path(folder)
    with (folder/'telemetry.csv').open() as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return
    t = np.array([float(r['host_s']) for r in rows])
    dt = np.diff(t)
    # Exclude gaps over 0.5 s from energy integration rather than inventing missing power.
    valid_dt = np.where((dt >= 0) & (dt <= .5), dt, 0)
    total = np.zeros(len(t)); energy = {}
    fig, axes = plt.subplots(4, 1, figsize=(12, 12), sharex=True, layout='constrained')
    # Display at most ten samples/second; integrate all saved snapshots.
    keep = np.r_[True, np.diff(np.floor(t*10)) > 0]
    for ch, (vin, iin, _, _, _) in console.CHANNEL_FIELDS.items():
        v = np.array([float(r[vin]) if r[vin] else np.nan for r in rows])/1000
        a = np.array([float(r[iin]) if r[iin] else np.nan for r in rows])/1000
        p = v*a; total += p
        energy[ch.upper()] = float(np.sum((p[:-1]+p[1:])*.5*valid_dt)/3600)
        for ax, values in zip(axes, [v, a, p]):
            ax.plot(t[keep]/60, values[keep], lw=.8, label=f'Channel {ch.upper()}')
    cumulative = np.r_[0, np.cumsum((total[:-1]+total[1:])*.5*valid_dt)/3600]
    axes[3].plot(t[keep]/60, total[keep], color='black', lw=.9)
    for ax, label in zip(axes, ['Input voltage (V)', 'Input current (A)', 'Input power (W)', 'Total input power (W)']):
        ax.set_ylabel(label); ax.grid(alpha=.25)
    axes[0].legend(ncol=5)
    axes[-1].set_xlabel('Time since auto command (minutes)')
    run = json.loads((folder/'run.json').read_text())
    suffix = '' if run['complete'] else ' - STOPPED EARLY / PARTIAL'
    fig.suptitle(f'Five-panel solar tracking{suffix}\nMeasured input energy: {cumulative[-1]:.2f} Wh')
    fig.supxlabel('Normal auto control; averaged sensor data. Electrical response to sunlight; irradiance is not measured.', fontsize=9)
    fig.savefig(folder/'solar_tracking.png', dpi=180); plt.close(fig)
    fig, ax = plt.subplots(figsize=(10, 4), layout='constrained')
    ax.plot(t[keep]/60, cumulative[keep])
    ax.set(xlabel='Time since auto command (minutes)', ylabel='Cumulative input energy (Wh)', title='Measured panel-side energy'+suffix)
    ax.grid(alpha=.25); fig.savefig(folder/'solar_energy.png', dpi=180); plt.close(fig)
    report = dict(channel_input_wh=energy, total_input_wh=float(cumulative[-1]),
                  integrated_seconds=float(valid_dt.sum()), excluded_gap_seconds=float(dt.sum()-valid_dt.sum()))
    (folder/'energy.json').write_text(json.dumps(report, indent=2)+'\n')
    print(f'Measured total input energy: {cumulative[-1]:.2f} Wh', flush=True)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port', required=True)
    p.add_argument('--duration-seconds', type=float, default=1200)
    p.add_argument('--output', type=Path, default=ROOT/'captures/solar_tracking')
    args = p.parse_args()
    if not math.isfinite(args.duration_seconds) or args.duration_seconds <= 0:
        p.error('Duration must be positive and finite')
    folder = args.output/(datetime.now().astimezone().strftime('%Y%m%d-%H%M%S-%f')+'_solar_tracking')
    print(f'Measurement folder: {folder}', flush=True)
    result = capture(args.port, folder, args.duration_seconds)
    if result['samples']:
        plot(folder)
    print(f'Complete: {result["complete"]}; STOP sent: {result["stop_command_sent"]}. Ordinary auto does not acknowledge shutdown.')
    if 'error' in result:
        print(result['error'])
    print(f'Saved: {folder}')
    return int(not result['complete'])


if __name__ == '__main__':
    raise SystemExit(main())
