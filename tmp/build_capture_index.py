import json
import re
from pathlib import Path

root = Path('captures')
folders = sorted((p for p in root.rglob('*') if p.is_dir() and re.match(r'2026110[678]-\d{6}-', p.name) and 'solar-best-off' not in p.parts), key=lambda p: p.name, reverse=True)
notes = {
 '181130': 'CV active during bumps; peak 48.016 V',
 '180728': 'CV active during bumps; peak 48.046 V',
 '180237': 'MPPT only, never reached CV; final 48.05 V / 4.04 A',
 '175858': 'post-reflash repeat; nearly zero settled charge current',
 '175608': '47.5 V target, 600 kHz, 8→4→8 A planned; interrupted on request before reflash',
 '175431': 'repeat; nearly zero settled charge current',
 '174939': 'nearly zero settled charge current; battery already near target',
 '171530': 'active P&O then CV; 20-minute CV hold, 0.5 A cutoff not reached',
 '165436': 'fixed P&O ownership; 50 mV early CV margin; 180 s CV hold',
 '165148': '5 ms output-feedback filter trial; subsequently discarded',
 '163948': 'CV reached before bump; settled half-gain comparison',
 '163739': 'charging/settling run before the next bumps',
 '163545': 'bumps before CV; charging data',
 '150246': 'preferred thesis taper plot in moving_average_5/charging.png; zero P&O updates, so CV/taper evidence only',
 '144310': '180 s hold after CV',
 '143410': 'stopped on request to lower target',
 '140722': 'added input-voltage limiting at 25 V',
 '135624': 'first Vin feed-forward comparison',
}
commands = {'mpp_cv':'measure_mpp_cv.py', 'mppt_cv':'measure_mppt_cv.py', 'measure':'measure_mppt_profile.py', 'efficiency':'measure_efficiency.py', 'pi':'measure_pi_response.py', 'pi_response':'measure_pi_response.py'}
lines = ['# Recent capture index', '', '6–8 November 2026, newest first; times are the local folder timestamps. Paths are relative to `captures/` and link to the raw data. Conditions come from saved metadata and the bench log; unknown settings are omitted. “Complete” means the capture finished, not that regulation was successful. Duplicate `solar-best-off` copies and derived plots are omitted.', '', 'Useful starting points: **8 Nov 18:11 / 18:07** for 600 kHz CV bumps; **17:15** for active MPPT-to-CV taper; **15:02** for the preferred older thesis taper (CV evidence only). Script names identify the capture tool/family; exact wrapper commands were not saved for every run.', '']
day = None
for p in folders:
    stamp = p.name[:15]
    date, time = stamp.split('-')
    if date != day:
        day = date
        lines += [f'## {date[:4]}-{date[4:6]}-{date[6:]}', '']
    meta = p/'run.json'
    d = json.loads(meta.read_text(encoding='utf-8-sig')) if meta.exists() else {}
    prof = d.get('profile', {})
    cmd = d.get('capture_command')
    script = commands.get(cmd, 'measure_mppt_profile.py')
    for part, tool in [('auto_profile','measure_auto_profile.py'),('solar_tracking','measure_solar_tracking.py'),('solar_five','measure_solar_five.py'),('mpp_recovery','measure_mpp_recovery.py'),('measure_pi_response','measure_pi_response.py')]:
        if part in p.name: script = tool
    if '600kHz_48p0V_bumps' in p.parts: script = 'run_600khz_48v_bumps.py'
    elif '600kHz_50p0V_bumps' in p.parts: script = 'run_600khz_50v_bumps.py'
    elif '600kHz_47p5V_bumps' in p.parts: script = 'run_600khz_bumps.py'
    bits = []
    if d.get('target_mv') is not None: bits.append(f"CV target {d['target_mv']/1000:g} V")
    steps = prof.get('steps', [])
    if steps:
        currents = [x['current_a'] for x in steps]
        if len(steps) <= 8:
            bits.append('PSU ' + '→'.join(f'{x:g}' for x in currents) + ' A')
            if 1 < len(steps) <= 3: bits.append('steps at ' + '/'.join(f"{x['time_s']:g}" for x in steps[1:]) + ' s')
        elif len(set(currents)) == 2: bits.append(f'PSU {min(currents):g}↔{max(currents):g} A repeated steps')
        else: bits.append(f'PSU {currents[0]:g}→{currents[-1]:g} A ramp/staircase ({len(steps)} setpoints)')
    elif d.get('current_limit_a') is not None: bits.append(f"PSU {d['current_limit_a']:g} A")
    if prof.get('voltage_limit_v') is not None: bits.append(f"{prof['voltage_limit_v']:g} V compliance")
    if d.get('pwm_frequency_hz'): bits.append(f"{d['pwm_frequency_hz']/1000:g} kHz")
    elif '300kHz' in p.parts: bits.append('300 kHz (folder label)')
    if 'kp' in d and 'ki' in d: bits.append(f"Kp/Ki {d['kp']:g}/{d['ki']:g}")
    if d.get('feedforward_enabled') is False: bits.append('feed-forward OFF')
    elif d.get('feedforward_filter_samples') == 5 or '5 fresh' in d.get('feedforward_filter',''): bits.append('Vin MA5 feed-forward')
    elif d.get('feedforward_filter') == 'none': bits.append('unfiltered Vin feed-forward')
    elif d.get('feedforward'): bits.append('Vin feed-forward')
    if 'solar' in p.name or 'mpp_recovery' in p.name:
        bits.append('solar, ' + d.get('controller','auto mode'))
        if 'sweep_min_v' in d: bits.append(f"sweep to {d['sweep_min_v']:g} V, {d['run_seconds']:g} s tracking")
        elif 'elapsed_seconds' in d: bits.append(f"{d['elapsed_seconds']:.0f} s recorded")
    if d.get('measurement',{}).get('fault'): bits.append('FAULT / partial')
    elif d.get('complete') is False: bits.append('incomplete' if not d.get('interrupted') else 'interrupted')
    elif d.get('complete') is True: bits.append('complete')
    else: bits.append('completion metadata unavailable')
    if d.get('active_samples') == 0: bits.append('no active samples')
    if d.get('scope_error'): bits.append('scope capture failed')
    if date == '20261108' and time in notes: bits.append(notes[time])
    raw = next((p/name for name in ['measure.csv','telemetry.csv','profile.csv'] if (p/name).exists()), p)
    rel = raw.relative_to(root).as_posix()
    lines += [f"- **{time[:2]}:{time[2:4]}:{time[4:]}** — `{script}` — {'; '.join(bits)}. [Data: {rel}]({rel})"]
out = root/'RECENT_CAPTURES.md'
out.write_text('\n'.join(lines)+'\n', encoding='utf-8')
print(f'Wrote {len(folders)} runs to {out}')
for p in folders:
    if not any((p/name).exists() for name in ['measure.csv','telemetry.csv','profile.csv']): print('Folder-only link:',p)
