"""Poster 07: partial P-V sweeps and independently tracked operating points.

Uses derived channel CSVs from the specified solar capture. The agreed auto
window excludes the first 2.5 s and final 3 s. Sweeps precede tracking, so
their peaks are references rather than simultaneous available-power readings.
Display starts at 60 W. Reference samples before MCU time 24.2 s are excluded:
the capture dwells near 23 V before the main descending sweep. Raw data is unchanged.
"""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CAPTURE = ROOT / "captures/solar-best-off/20261107-123221-667136_solar_five-best"
COLORS = ["#2878b5", "#d17a22", "#29945c", "#c44949", "#8861b5"]


def read_points(path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        points = np.array([[float(row[key]) for key in ("mcu_s", "vin_v", "pin_w")]
                           for row in csv.DictReader(stream)])
    if not len(points) or not np.isfinite(points).all():
        raise ValueError(f"Expected finite channel data: {path}")
    return points


def make_figure(capture):
    processing = json.loads((capture / "plot_processing.json").read_text())
    if processing["trim_start_seconds"] != 2.5 or processing["trim_end_seconds"] != 3:
        raise ValueError("Expected the agreed 2.5 s start / 3 s end trim")
    plt.rcParams.update({"font.family": "Arial", "font.size": 10,
                         "axes.labelsize": 10, "xtick.labelsize": 9,
                         "ytick.labelsize": 9, "svg.fonttype": "none"})
    fig, ax = plt.subplots(figsize=(22 / 2.54, 22 / 2.54))
    fig.subplots_adjust(left=.11, right=.96, bottom=.24, top=.90)
    report = {"capture": str(capture), "processing": processing,
              "reference_start_mcu_s": 24.2, "display_power_limits_w": [60, 120],
              "channels": {}}
    for ch, color in zip("abcde", COLORS):
        sweep = read_points(capture / f"channel_{ch}_iv.csv")
        sweep = sweep[sweep[:, 0] >= 24.2]
        if not len(sweep):
            raise ValueError(f"No reference samples after cutoff for channel {ch}")
        active = read_points(capture / f"channel_{ch}_active.csv")
        if (active[:, 0].min() < processing["auto_start_cutoff_mcu_s"] or
                active[:, 0].max() > processing["auto_cutoff_mcu_s"]):
            raise ValueError(f"Channel {ch} active data lies outside the trim window")
        peak = sweep[np.argmax(sweep[:, 2])]
        ax.plot(sweep[:, 1], sweep[:, 2], color=color, lw=1.4,
                label=f"Channel {ch.upper()}")
        ax.scatter(active[:, 1], active[:, 2], color=color, s=9,
                   alpha=.5, linewidths=0, zorder=3)
        ax.set(xlabel="PV input voltage (V)",
               ylabel="PV input power (W)", xlim=(15, 25), ylim=(60, 120),
               xticks=np.arange(15, 26, 2), yticks=np.arange(60, 121, 10))
        ax.grid(color="#e6e9ed", lw=.5)
        ax.set_axisbelow(True)
        for spine in ax.spines.values():
            spine.set_color("black")
        report["channels"][ch.upper()] = dict(
            active_points=len(active), sweep_peak_w=float(peak[2]),
            sweep_peak_v=float(peak[1]), mean_tracked_power_w=float(active[:, 2].mean()))
    fig.legend(*ax.get_legend_handles_labels(), loc="lower center",
               bbox_to_anchor=(.53, .15), ncol=5, frameon=False, fontsize=9)
    handles = [Line2D([], [], color="#596b80", lw=1.4, label="Preceding P–V sweep"),
               Line2D([], [], marker="o", ls="none", color="#253342", ms=4,
                      label="Tracked operating points")]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(.53, .10),
               ncol=3, frameon=False, fontsize=9)
    fig.suptitle("Independent MPPT across five solar channels", y=.96,
                 fontsize=13, fontweight="bold")
    fig.text(.5, .035, "Partial sweeps precede tracking; sunlight may vary.\n"
             "Auto trimmed 2.5 s / 3 s; reference sweep shown from 24.2 s MCU time.",
             ha="center", fontsize=8, color="#596b80")
    return fig, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, default=DEFAULT_CAPTURE)
    parser.add_argument("--output", type=Path,
                        default=Path(__file__).parent / "output/07_independent_mppt")
    args = parser.parse_args()
    fig, report = make_figure(args.capture)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    path = args.output.with_suffix(".png")
    fig.savefig(path, dpi=300, facecolor="white")
    print(path)
    args.output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
    plt.close(fig)


if __name__ == "__main__":
    main()
