"""Poster 08: channel input power throughout the user-identified shading run.

Preserves the full recorded host-time interval and computes power from each
saved voltage/current pair. No additional smoothing or inferred shade timing.
The capture was manually interrupted; it is not the requested 1200 s record.
"""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CAPTURE = ROOT / "captures/solar-best-off/20261107-142753-868030_shading"
COLORS = ["#2878b5", "#d17a22", "#29945c", "#c44949", "#8861b5"]


def make_figure(capture):
    with (capture / "telemetry.csv").open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    run = json.loads((capture / "run.json").read_text())
    times = np.array([float(row["host_s"]) for row in rows])
    if not len(times) or not np.isfinite(times).all() or np.any(np.diff(times) < 0):
        raise ValueError("Expected finite nondecreasing host timestamps")
    plt.rcParams.update({"font.family": "Arial", "font.size": 10,
                         "axes.labelsize": 11, "xtick.labelsize": 9,
                         "ytick.labelsize": 9, "svg.fonttype": "none"})
    fig, axes = plt.subplots(5, 1, sharex=True, figsize=(22 / 2.54, 22 / 2.54))
    fig.subplots_adjust(left=.13, right=.96, bottom=.15, top=.90, hspace=.16)
    report = dict(capture=str(capture), complete=run["complete"],
                  first_host_s=float(times[0]), last_host_s=float(times[-1]),
                  samples=len(rows), smoothing="None", channels={})
    for ch, color, ax in zip("abcde", COLORS, axes):
        prefix = "" if ch == "a" else ch + "_"
        voltage = np.array([float(row[prefix + "vin_mv"]) if row[prefix + "vin_mv"]
                            else np.nan for row in rows]) / 1000
        current = np.array([float(row[prefix + "iin_ma"]) if row[prefix + "iin_ma"]
                            else np.nan for row in rows]) / 1000
        power = voltage * current
        # Break the trace at host gaps over 0.5 s, matching the capture tool.
        plotted = power.copy()
        plotted[np.r_[False, np.diff(times) > .5]] = np.nan
        ax.plot(times, plotted, color=color, lw=1)
        ax.set(ylim=(-12, 170), yticks=[0, 80, 160], xlim=(0, 120))
        ax.text(.015, .80, f"Channel {ch.upper()}", transform=ax.transAxes,
                color=color, fontsize=10, fontweight="bold")
        ax.grid(color="#e6e9ed", lw=.5)
        ax.set_axisbelow(True)
        for spine in ax.spines.values():
            spine.set_color("black")
        report["channels"][ch.upper()] = dict(min_power_w=float(np.nanmin(power)),
                                                max_power_w=float(np.nanmax(power)))
    axes[-1].set(xlabel="Time since auto command (s)", xticks=np.arange(0, 121, 20))
    fig.supylabel("Measured PV input power (W)", x=.025, fontsize=11)
    fig.suptitle("Shading recovery across five MPPT channels", y=.96,
                 fontsize=13, fontweight="bold")
    fig.text(.5, .045, "Full recorded interval; capture manually stopped.\n"
             "Host timestamps; averaged sensor readings. Irradiance was not measured.",
             ha="center", fontsize=8, color="#596b80")
    return fig, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, default=DEFAULT_CAPTURE)
    parser.add_argument("--output", type=Path,
                        default=Path(__file__).parent / "output/08_shading_recovery")
    args = parser.parse_args()
    fig, report = make_figure(args.capture)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    for extension in ("png", "svg"):
        path = args.output.with_suffix("." + extension)
        fig.savefig(path, dpi=300, facecolor="white")
        print(path)
    args.output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
    plt.close(fig)


if __name__ == "__main__":
    main()
