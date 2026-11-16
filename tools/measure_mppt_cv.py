#!/usr/bin/env python3
"""Channel-A MPPT/CV transition capture: default 48 V, 35 V / 4 A PSU."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from queue import Queue
from threading import Event

import console
import measure
import measure_mppt_profile as runner
from current_profile import CurrentStep
from sps5162x import SPS5162X


class CvReference:
    def __init__(self, target: float, after_cv: float | None = None, stop_current: float | None = None):
        if not math.isfinite(target) or not 5 <= target <= 50:
            raise ValueError("Output target must be 5..50 V")
        self.target_mv = round(target * 1000)
        self.queue = Queue()
        self.ready = Event()
        self.sent_at = None
        self.started_at = None
        self.switching = False
        self.transitions = []
        if after_cv is not None and (not math.isfinite(after_cv) or after_cv <= 0):
            raise ValueError("Post-CV hold must be positive seconds")
        if stop_current is not None and (after_cv is None or not math.isfinite(stop_current) or stop_current <= 0):
            raise ValueError("Current termination needs a positive threshold and a finite post-CV time limit")
        self.stop_current = stop_current
        self.low_current_since = None
        self.last_current_sample = None
        self.finish_reason = None
        self.after_cv = after_cv
        self.cv_entry_s = None
        self.finish = Event()

    def sample(self, row):
        if row["end"] or row["fault"]:
            return
        if row["channel"] != "A" or not row["flags"] & measure.MPPT_CV:
            raise ValueError("Output CV firmware identifier missing")
        now = row["t_host_s"]
        if self.sent_at is None and row["valid"]:
            self.queue.put(console.encode(console.OPCODES["mppt_cv_target"],
                                          self.target_mv.to_bytes(2, "little")))
            self.sent_at = now
        if self.sent_at is not None and not self.ready.is_set() and now - self.sent_at > 2:
            raise TimeoutError("Output reference was not acknowledged within 2 s")
        if row["flags"] & measure.START_ACCEPTED and self.started_at is None:
            self.started_at = now
        self.switching |= row["valid"] and row["switching"]
        if row["valid"] and row["switching"] and self.after_cv is not None:
            if row["flags"] & measure.CV_PHASE and self.cv_entry_s is None:
                self.cv_entry_s = row["t_s"]
                print(f"CV entered at MCU {self.cv_entry_s:.3f} s; holding {self.after_cv:g} s", flush=True)
            if self.cv_entry_s is not None and not self.finish.is_set():
                t = row["t_s"]
                if self.stop_current is not None:
                    continuous = (self.last_current_sample is not None and
                                  0 < t - self.last_current_sample <= .01 and not row.get("sequence_gap", 0))
                    amps = float(row["iout_ma"]) / 1000
                    low = bool(row["flags"] & measure.CV_PHASE) and math.isfinite(amps) and amps < self.stop_current
                    if not low:
                        self.low_current_since = None
                    elif self.low_current_since is None or not continuous:
                        self.low_current_since = t
                    elif t - self.low_current_since >= 1.0:
                        self.finish_reason = "output_current_below_threshold"
                        self.finish.set()
                    self.last_current_sample = t
                if t - self.cv_entry_s >= self.after_cv and not self.finish.is_set():
                    self.finish_reason = "post_cv_time_limit"
                    self.finish.set()
                if self.finish.is_set():
                    print(f"CV stop condition at MCU {t:.3f} s: {self.finish_reason}", flush=True)
        else:
            self.low_current_since = None
            self.last_current_sample = None
        if self.started_at is not None and not self.switching and now - self.started_at > 30:
            raise TimeoutError("No PWM startup within 30 s; check solar input and target reachability")

    def diagnostic(self, row):
        if row.get("phase_transition"):
            self.transitions.append(dict(t_s=row["t_s"], t_host_s=row["t_host_s"],
                                         phase="CV" if row["cv_phase"] else "MPPT"))
        if row["channel"] == "A" and row["updated"] and row["target_mv"] == self.target_mv:
            self.ready.set()


def capture(port: str, seconds: float, target: float, output: Path, *, resource=None, current=4.0, after_cv=None, make_plots=True, stop_current=None):
    # Reserve 30 s below the firmware's 3600 s timeout for setup/shutdown.
    if not math.isfinite(seconds) or not 5 <= seconds <= 3570:
        raise ValueError("PSU hold must be 5..3570 seconds (firmware timeout is 3600 s)")
    reference = CvReference(target, after_cv, stop_current)
    if not math.isfinite(current) or not 0 < current <= 8:
        raise ValueError("PSU current must be >0 and <=8 A")
    steps = [CurrentStep(0, current)]
    with SPS5162X.open(resource, max_current_a=current, max_voltage_v=35.0) as supply:
        result = runner.capture(supply, port, steps,
                                output_dir=output, voltage_limit_v=35.0, final_hold_s=seconds,
                                capture_command="mppt_cv", command_queue=reference.queue,
                                startup_ready=reference.ready, on_measurement_sample=reference.sample,
                                on_diagnostic=reference.diagnostic,
                                finish_event=reference.finish if after_cv is not None else None,
                                make_plots=make_plots)
    result.update(target_mv=reference.target_mv, feedback="channel A INA output voltage",
                  kp=0.002, ki=0.30, feedforward="clamp(1000*(1-Vin/Vtarget), 0, 700) + PI correction",
                  feedforward_filter="causal 5 fresh control samples; reset on start or >3 ms gap",
                  hysteresis_mv=1000, cv_entry_margin_mv=0, input_kp=0.004, input_ki=0.60,
                  po_step_mv=100, po_period_ms=20, po_average_ms=10,
                  duty_selection="input PI before CV entry; min(output CV + feedforward, input PI) in CV; inactive PI tracks",
                  po_seed="measured Vin clamped to search bounds, at start and CV exit",
                  switching_observed=reference.switching, current_limit_a=current,
                  transitions=reference.transitions, after_cv_s=after_cv, cv_entry_s=reference.cv_entry_s,
                  post_cv_hold_complete=reference.finish_reason == "post_cv_time_limit",
                  cv_stop_condition_met=reference.finish.is_set(), stop_reason=reference.finish_reason,
                  stop_current_a=stop_current, current_dwell_s=1.0 if stop_current is not None else None)
    result["complete"] = result["complete"] and reference.switching
    if after_cv is not None and not reference.finish.is_set():
        result["complete"] = False
        result.setdefault("error", "Time limit reached before CV entry plus the requested hold completed")
    Path(result["folder"]).joinpath("run.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    parser.add_argument("--target", type=float, default=48.0)
    parser.add_argument("--seconds", type=float, default=300)
    parser.add_argument("--output", type=Path, default=Path("captures/mppt_cv_test"),
                        help="Parent capture directory (default: captures/mppt_cv_test)")
    parser.add_argument("--resource", help="PSU VISA resource; defaults to the sole SPS USB device")
    parser.add_argument("--current", type=float, default=4.0, help="PSU current limit in A (default: 4)")
    parser.add_argument("--after-cv", type=float, help="Stop this many seconds after first firmware CV entry")
    parser.add_argument("--stop-current", type=float, help="After CV entry, stop below this output current for1 s; requires --after-cv")
    parser.add_argument("--no-plots", action="store_true", help="Defer large plots until after capture")
    args = parser.parse_args()
    try:
        result = capture(args.port, args.seconds, args.target, args.output, resource=args.resource, current=args.current,
                         after_cv=args.after_cv, make_plots=not args.no_plots, stop_current=args.stop_current)
        print(json.dumps(result, indent=2))
        print(f"Saved: {result['folder']}")
        return int(not result["complete"])
    except Exception as exc:
        print(f"CV capture failed: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
