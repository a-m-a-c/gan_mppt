"""Output voltage/current through MPPT-to-CV charging, MCU time 10..1000 s."""
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FormatStrFormatter
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CAPTURE = ROOT / 'captures/mppt_cv_test/target_47p5V_600kHz_taper_0p5A/20261108-171530-735703_measure_mppt_cv'
OUTPUT = Path(__file__).parent / 'output/09_mppt_cv_charge'


def main(output=OUTPUT, show_title=True):
    with (CAPTURE / 'measure_mppt.csv').open(newline='') as stream:
        transition = next(float(r['t_s']) for r in csv.DictReader(stream)
                          if r['cv_phase'] == 'True')
    # Display 100 ms means without modifying raw data.
    bins = {}
    with (CAPTURE / 'measure.csv').open(newline='') as stream:
        for row in csv.DictReader(stream):
            t = float(row['t_s'])
            if t > 1000:
                break
            if t < 10:
                continue
            if row['valid'] != 'True' or row['switching'] != 'True':
                continue
            key = int(t * 10)
            values = bins.setdefault(key, [])
            values.append((t, float(row['vout_mv']) / 1000,
                           float(row['iout_ma']) / 1000))
    points = np.array([np.mean(bins[k], axis=0) for k in sorted(bins)])
    # Ten displayed samples span 1 s; centre each mean on its source timestamps.
    kernel = np.ones(10) / 10
    points = np.column_stack([np.convolve(points[:, column], kernel, mode='valid')
                              for column in range(3)])
    plt.rcParams.update({'font.family': 'Arial', 'font.size': 24,
                         'axes.labelsize': 24, 'xtick.labelsize': 24,
                         'ytick.labelsize': 24, 'svg.fonttype': 'none',
                         'mathtext.fontset': 'custom', 'mathtext.rm': 'Arial',
                         'mathtext.it': 'Arial:italic'})
    fig, axes = plt.subplots(2, 1, sharex=True, figsize=(22.14 / 2.54, 8.89 / 2.54),
                             layout='constrained')
    for ax, column, color, label in zip(axes, [1, 2], ['#2878b5', '#d17a22'],
                                      [r'$V_{\mathrm{bus}}$ (V)', r'$I_{\mathrm{bus}}$ (A)']):
        ax.plot(points[:, 0], points[:, column], color=color, lw=1.6)
        ax.axvline(transition, color='#525252', ls='--', lw=1.5)
        ax.set_ylabel(label)
        ax.set_xlim(10, 1000)
        ax.grid(color='#e6e9ed', lw=.7)
        ax.set_axisbelow(True)
    for label, x in [('MPPT charging', (10 + transition) / 2),
                     ('CV charging', (transition + 1000) / 2)]:
        axes[0].text(x, .08, label, transform=axes[0].get_xaxis_transform(),
                     ha='center', va='bottom', fontsize=16, color='#c62828')
    axes[1].yaxis.set_major_formatter(FormatStrFormatter('%.1f'))
    fig.align_ylabels(axes)
    axes[1].set_xlabel('Time from MCU capture start (s)')
    if show_title:
        fig.suptitle('MPPT-to-CV battery charging', fontsize=30, fontstyle='italic')
    output.parent.mkdir(parents=True, exist_ok=True)
    for extension in ('png', 'svg', 'pdf'):
        fig.savefig(output.with_suffix('.' + extension), dpi=300, facecolor='white')
    output.with_suffix('.json').write_text(json.dumps(dict(
        capture=str(CAPTURE), time_window_mcu_s=[10, 1000],
        cv_entry_mcu_s=transition, displayed_signals=['vout', 'iout'],
        processing='100 ms bin means, then centred 10-sample moving average (1 s); valid windows only; no interpolation',
        target_v=47.5, pwm_frequency_hz=600000,
        figure_width_cm=22.14, figure_height_cm=8.89), indent=2) + '\n')
    plt.close(fig)
    print(output)


if __name__ == '__main__':
    main()
