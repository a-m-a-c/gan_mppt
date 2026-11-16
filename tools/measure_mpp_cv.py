#!/usr/bin/env python3
"""Channel-A output CV capture with a 35 V / 8 A PSU, default 43.3 V reference."""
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
    def __init__(self, target: float):
        if not math.isfinite(target) or not 5 <= target <= 50:
            raise ValueError("Output target must be 5..50 V")
        self.target_mv = round(target * 1000)
        self.queue = Queue()
        self.ready = Event()
        self.sent_at = None
        self.started_at = None
        self.switching = False

    def sample(self, row):
        if row["end"] or row["fault"]:
            return
        if row["channel"] != "A" or not row["flags"] & measure.MPP_CV:
            raise ValueError("Output CV firmware identifier missing")
        now = row["t_host_s"]
        if self.sent_at is None and row["valid"]:
            self.queue.put(console.encode(console.OPCODES["mpp_cv_target"],
                                          self.target_mv.to_bytes(2, "little")))
            self.sent_at = now
        if self.sent_at is not None and not self.ready.is_set() and now - self.sent_at > 2:
            raise TimeoutError("Output reference was not acknowledged within 2 s")
        if row["flags"] & measure.START_ACCEPTED and self.started_at is None:
            self.started_at = now
        self.switching |= row["valid"] and row["switching"]
        if self.started_at is not None and not self.switching and now - self.started_at > 30:
            raise TimeoutError("No PWM startup within 30 s; check solar input and target reachability")

    def diagnostic(self, row):
        if row["channel"] == "A" and row["updated"] and row["target_mv"] == self.target_mv:
            self.ready.set()


def capture(port: str, seconds: float, target: float, output: Path, *, resource=None, bump=False):
    # Reserve 30 s below the firmware's 600 s timeout for capture/setup/shutdown.
    if not math.isfinite(seconds) or not 5 <= seconds <= 570:
        raise ValueError("PSU hold must be 5..570 seconds (firmware timeout is 600 s)")
    reference = CvReference(target)
    steps = ([CurrentStep(0, 4.0), CurrentStep(15.0, 2.0),
              CurrentStep(20.0, 4.0)] if bump else [CurrentStep(0, 8.0)])
    if bump and seconds <= 20:
        raise ValueError("Bump duration must exceed the return to 4 A at 20 s")
    final_hold = seconds - 20 if bump else seconds
    with SPS5162X.open(resource, max_current_a=4.0 if bump else 8.0, max_voltage_v=35.0) as supply:
        result = runner.capture(supply, port, steps,
                                output_dir=output, voltage_limit_v=35.0, final_hold_s=final_hold,
                                capture_command="mpp_cv", command_queue=reference.queue,
                                startup_ready=reference.ready, on_measurement_sample=reference.sample,
                                on_diagnostic=reference.diagnostic)
    result.update(target_mv=reference.target_mv, feedback="channel A INA output voltage",
                  kp=0.004, ki=0.60, feedforward="clamp(1000*(1-Vin/Vtarget), 0, 700) + PI correction",
                  vin_floor_mv=25000, input_kp=0.004, input_ki=0.60,
                  duty_selection="min(output CV + feedforward, input voltage PI); inactive PI tracks selected duty",
                  switching_observed=reference.switching, bump=bump)
    result["complete"] = result["complete"] and reference.switching
    Path(result["folder"]).joinpath("run.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    parser.add_argument("--target", type=float, default=43.3)
    parser.add_argument("--seconds", type=float, default=120)
    parser.add_argument("--output", type=Path, default=Path("captures/cv_test"),
                        help="Parent capture directory (default: captures/cv_test)")
    parser.add_argument("--resource", help="PSU VISA resource; defaults to the sole SPS USB device")
    parser.add_argument("--bump", action="store_true", help="Step to 2 A at 15 s and back to 4 A at 20 s")
    args = parser.parse_args()
    try:
        result = capture(args.port, args.seconds, args.target, args.output, resource=args.resource, bump=args.bump)
        print(json.dumps(result, indent=2))
        print(f"Saved: {result['folder']}")
        return int(not result["complete"])
    except Exception as exc:
        print(f"CV capture failed: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
