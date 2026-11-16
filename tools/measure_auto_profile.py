"""Capture PSU current transitions with the unmodified auto controller and WaveSurfer."""
import argparse
import csv
from datetime import datetime
import json
from pathlib import Path
from threading import Event, Thread
import time

import console
from current_profile import load_steps, run_current_profile, validate_profile
from sps5162x import SPS5162X
from wavesurfer import WaveSurfer

ROOT = Path(__file__).resolve().parents[1]


def capture_auto_profile(supply, board, steps, *, output_dir, final_hold_s=1, scope=None, voltage=30):
    steps = list(steps)
    validate_profile(steps, voltage, supply.max_voltage_v, supply.max_current_a, final_hold_s, .5)
    duration = steps[-1].time_s + final_hold_s
    if scope is not None and not 0 < duration <= 16:
        raise ValueError('Scope profiles must fit within 16 seconds')
    folder = Path(output_dir) / (datetime.now().astimezone().strftime('%Y%m%d-%H%M%S-%f') + '_auto_profile')
    folder.mkdir(parents=True)
    result = dict(folder=str(folder), complete=False, controller='actual mode_auto',
                  pi_telemetry_period_ms=40, po_minimum_period_ms=100,
                  sensor_adc_config='0xBB6A', output_off_confirmed=False,
                  frequency_note='Auto retains existing PWM frequency; firmware default 300 kHz, not read back',
                  telemetry_note='Host snapshots of normal console telemetry; not synchronized ADC samples')
    origin = time.monotonic()
    finished, abort = Event(), Event()
    monitor = None
    auto_sent = False

    def stop_board():
        board.send(console.OPCODES['stop'])
        result['stop_command_sent_s'] = time.monotonic() - origin
        # Normal auto telemetry has no END acknowledgement; do not claim PWM confirmation.
        time.sleep(.1)

    def watch():
        previous = -1
        fresh = time.monotonic()
        try:
            with (folder / 'telemetry.csv').open('w', newline='') as handle:
                writer = csv.DictWriter(handle, ['host_s'] + list(console.STREAM_NAMES))
                writer.writeheader()
                while not finished.wait(.02):
                    with board.lock:
                        values = dict(board.latest)
                        frames = board.parser.frames
                    now = time.monotonic()
                    if frames != previous:
                        previous, fresh = frames, now
                        writer.writerow({'host_s': now-origin, **{k: values.get(k) for k in console.STREAM_NAMES}})
                        handle.flush()
                    if not board.running or now-fresh > 1:
                        raise RuntimeError('MCU telemetry stopped')
                    if (values.get('vbus_mv',0) or 0) > 50000:
                        raise RuntimeError('Bus exceeds 50 V')
                    if auto_sent and (values.get('duty',0) or 0) > 0:
                        result.setdefault('first_nonzero_duty_s', now-origin)
        except BaseException as error:
            result['monitor_error'] = f'{type(error).__name__}: {error}'
            abort.set()

    def start_auto(step):
        nonlocal auto_sent
        if not auto_sent:
            board.send(console.OPCODES['auto'])
            auto_sent = True
            result['auto_command_sent_s'] = time.monotonic()-origin
        elif step.time_s >= 5 and 'first_nonzero_duty_s' not in result:
            raise RuntimeError('Auto did not reach nonzero channel A duty before transitions')

    print(f'Measurement folder: {folder}', flush=True)
    try:
        supply.set_output(False)
        stop_board()
        deadline = time.monotonic()+3
        while True:
            with board.lock:
                available = all(k in board.latest for k in console.STREAM_NAMES)
            if available:
                break
            if time.monotonic() >= deadline:
                raise TimeoutError('Normal console telemetry unavailable')
            time.sleep(.05)
        monitor = Thread(target=watch, daemon=True)
        monitor.start()
        if scope is not None:
            print('Preparing scope; PSU remains off.', flush=True)
            scope.arm(duration)
        print('Running actual auto mode with the PSU transition profile.', flush=True)
        result['profile'] = run_current_profile(supply, steps, voltage_limit_v=voltage,
            capture_folder=folder, clock_origin=origin, final_hold_s=final_hold_s,
            stop_event=abort, make_plots=False, on_setpoint=start_auto, on_complete=stop_board)
        if abort.is_set():
            raise RuntimeError(result.get('monitor_error','Monitor aborted'))
        if 'first_nonzero_duty_s' not in result:
            raise RuntimeError('No nonzero channel A duty observed')
        result['complete'] = result['profile']['complete']
    except BaseException as error:
        result['error'] = f'{type(error).__name__}: {error}'
        result['interrupted'] = isinstance(error, KeyboardInterrupt)
    finally:
        try:
            stop_board()
        except BaseException as error:
            result['stop_error'] = str(error)
            result['complete'] = False
        try:
            supply.set_output(False)
            result['output_off_confirmed'] = True
        except BaseException as error:
            result['shutdown_error'] = str(error)
            result['complete'] = False
        finished.set()
        if monitor is not None:
            monitor.join(timeout=2)
        if scope is not None and scope.trigger_requested_at is not None:
            try:
                result['scope'] = scope.save_capture(folder)
            except BaseException as error:
                result['scope_error'] = f'{type(error).__name__}: {error}'
                result['complete'] = False
        (folder/'run.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',required=True)
    parser.add_argument('--profile',type=Path,default=ROOT/'tools/profiles/mppt_8_2_1s_5cycles_startup.csv')
    parser.add_argument('--final-hold',type=float,default=1)
    parser.add_argument('--voltage',type=float,default=30)
    parser.add_argument('--scope',action='store_true')
    parser.add_argument('--resource')
    parser.add_argument('--scope-resource')
    parser.add_argument('--output',type=Path,default=ROOT/'captures')
    args = parser.parse_args()
    scope = board = None
    try:
        steps = load_steps(args.profile)
        with SPS5162X.open(args.resource) as supply:
            try:
                board = console.Board(args.port)
                if args.scope:
                    scope = WaveSurfer.open(args.scope_resource,manager=supply._manager)
                result = capture_auto_profile(supply,board,steps,output_dir=args.output,
                    final_hold_s=args.final_hold,scope=scope,voltage=args.voltage)
            finally:
                if scope is not None:
                    scope.close()
                if board is not None:
                    board.close()
        print(f"Complete: {result['complete']}; supply OFF confirmed: {result['output_off_confirmed']}")
        for key in ('error','monitor_error','stop_error','shutdown_error','scope_error'):
            if key in result: print(f'{key}: {result[key]}')
        print(f"Saved: {result['folder']}")
        return int(not result['complete'])
    except Exception as error:
        print(f'Auto capture failed: {error}')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
