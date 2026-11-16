"""Poster panel 2: measured conversion efficiency for the fixed-voltage staircase.

Uses existing 1 s settled averages without extra smoothing. Frequencies are capture
labels, not telemetry readback; calibration uncertainty is unestablished.
"""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_300 = ROOT / "captures/measure_effiency/300kHz/staircase/20261107-111302-749560_measure_efficiency/comparison/conversion_efficiency.csv"
DEFAULT_600 = None


def read_curve(path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        points = np.array([[float(row["mean_pin_w"]), float(row["efficiency_pct"]),
                            float(row["mean_pin_w"]) - float(row["mean_pout_w"])]
                           for row in csv.DictReader(stream)])
    if points.size == 0 or not np.isfinite(points).all():
        raise ValueError(f"Expected finite power and efficiency values: {path}")
    points = points[points[:, 0] >= 25]
    if not len(points):
        raise ValueError(f"No efficiency points at or above 25 W: {path}")
    return points


def make_figure(csv_300, csv_600, show_loss=True):
    curves = [(300, read_curve(csv_300), "#168b87")]
    if csv_600 is not None:
        curves.append((600, read_curve(csv_600), "#b86632"))
    plt.rcParams.update({
        "font.family": "Arial", "font.size": 24,
        "axes.labelsize": 24, "xtick.labelsize": 24, "ytick.labelsize": 24,
        "svg.fonttype": "none", "pdf.fonttype": 42,
    })
    fig, ax = plt.subplots(figsize=(24.4 / 2.54, 13.4 / 2.54))
    fig.subplots_adjust(left=.145, right=.865 if show_loss else .975, bottom=.32, top=.84)
    loss_ax = ax.twinx() if show_loss else None
    loss_color = "#b86632"
    for frequency, points, color in curves:
        ax.plot(points[:, 0], points[:, 1], color=color, lw=1.3,
                marker="o", ms=2, markeredgewidth=0, label=f"Efficiency ({frequency} kHz)")
        if show_loss:
            loss_ax.plot(points[:, 0], points[:, 2], color=loss_color, lw=1.2,
                         linestyle="-", label=f"Power loss ({frequency} kHz)")
    peak = curves[0][1][np.argmax(curves[0][1][:, 1])]
    ax.scatter(*peak[:2], s=20, color=curves[0][2], zorder=4)
    ax.annotate(f"{peak[1]:.1f}%\nat {peak[0]:.0f} W input",
                xy=peak[:2], xytext=(peak[0], 98.3), fontsize=24, ha="center", va="center",
                arrowprops={"arrowstyle": "-", "color": "#253342", "lw": .8,
                            "connectionstyle": "arc3,rad=0"})
    all_points = np.concatenate([points for _, points, _ in curves])
    ax.set(xlabel="Input power (W)", ylabel="Efficiency (%)",
           xlim=(25, max(200, np.ceil(all_points[:, 0].max() / 10) * 10)),
           ylim=(97, 100))
    ax.set_yticks(np.arange(97, 101, 1))
    ax.set_yticks(np.arange(97.5, 100, 1), minor=True)
    ax.set_xticks([25, 50, 100, 150, 200])
    ax.tick_params(axis="both", pad=9)
    ax.yaxis.set_label_coords(.07, .59, transform=fig.transFigure)
    ax.xaxis.set_label_coords(.50, .20, transform=fig.transFigure)
    if show_loss:
        loss_ax.set_ylabel("Power loss (W)", color=loss_color)
        loss_ax.set_ylim(0, 5)
        loss_ax.tick_params(axis="y", colors=loss_color, pad=9)
        loss_ax.yaxis.set_label_coords(.945, .59, transform=fig.transFigure)
    ax.yaxis.label.set_color("black")
    ax.tick_params(axis="y", which="both", colors="black")
    ax.grid(color="#e6e9ed", lw=.5)
    ax.grid(which="minor", axis="y", color="#e6e9ed", lw=.5)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_color("black")
        spine.set_linewidth(1)
    title = "Conversion Efficiency" + (" and Power Loss" if show_loss else "")
    fig.suptitle(title, x=.50, y=.985, fontsize=30, fontstyle="italic")
    handles, labels = ax.get_legend_handles_labels()
    loss_handles, loss_labels = loss_ax.get_legend_handles_labels() if show_loss else ([], [])
    fig.legend(handles + loss_handles, labels + loss_labels, loc="center",
               bbox_to_anchor=(.50, .07), borderaxespad=0, borderpad=0,
               ncol=2, frameon=False, fontsize=24,
               handlelength=1.2, columnspacing=.8)
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv-300", type=Path, default=DEFAULT_300)
    parser.add_argument("--csv-600", type=Path, default=DEFAULT_600)
    parser.add_argument("--output", type=Path,
                        default=Path(__file__).resolve().parent / "output/02_conversion_efficiency",
                        help="Output stem (writes .png and _with_power_loss.png)")
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    for show_loss in (False, True):
        fig = make_figure(args.csv_300, args.csv_600, show_loss=show_loss)
        stem = args.output.with_suffix("")
        suffix = "_with_power_loss.png" if show_loss else ".png"
        path = stem.parent / (stem.name + suffix)
        fig.savefig(path, dpi=300, facecolor="white")
        print(path)
        plt.close(fig)


if __name__ == "__main__":
    main()
