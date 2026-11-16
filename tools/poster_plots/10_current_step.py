"""Annotate the original oscilloscope capture without reconstructing traces."""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from PIL import Image

HERE = Path(__file__).resolve().parent


def main(output=HERE / 'output/10_current_step', show_title=True,
         current_probe_v_per_a=0.01):
    # User confirmed 10 mV/A: 500 mV/div = 50 A/div; 20 mV/div = 2 A/div.
    if current_probe_v_per_a is None or current_probe_v_per_a <= 0:
        raise ValueError('Specify the capture current-probe sensitivity in V/A')
    source = Image.open(HERE / 'assets/10_scope_pulse.png')
    plt.rcParams.update({'font.family': 'Arial', 'font.size': 24,
                         'svg.fonttype': 'none', 'pdf.fonttype': 42,
                         'mathtext.fontset': 'custom', 'mathtext.rm': 'Arial',
                         'mathtext.it': 'Arial:italic'})
    fig = plt.figure(figsize=(30 / 2.54, (15 * 30 / 21.5) / 2.54), facecolor='white')
    if show_title:
        fig.suptitle('Input-current step response', y=.98, fontsize=30,
                     fontstyle='italic')
    colors = ['#00bfc5', '#b5a500', '#df0086', '#edc500']
    fig.legend([Line2D([], [], color=c, lw=2) for c in colors],
               [r'$V_{\mathrm{bus}}$: 2 V/div', r'$V_{\mathrm{pv}}$: 10 V/div',
                rf'$I_{{\mathrm{{pv}}}}$: {0.5 / current_probe_v_per_a:g} A/div',
                rf'$I_{{\mathrm{{pv,filt}}}}$: {0.02 / current_probe_v_per_a:g} A/div'],
               loc='lower center', bbox_to_anchor=(.5, .035), ncol=4,
               frameon=False, fontsize=24, handlelength=1,
               handletextpad=.3, columnspacing=.7)
    upper = fig.add_axes([.025, .53, .95, .32])
    lower = fig.add_axes([.025, .19, .95, .29])
    # Crop only scope chrome; keep the waveform pixels and grid unchanged.
    upper.imshow(source.crop((12, 40, 1012, 255)), aspect='auto', extent=(0, 1, 0, 1))
    lower.imshow(source.crop((12, 271, 1012, 486)), aspect='auto', extent=(0, 1, 0, 1))
    for ax in (upper, lower):
        ax.set_axis_off()
    # Time and voltage scales are retained from the uncropped scope screenshot.
    upper.text(.99, .96, '2 s/div', transform=upper.transAxes,
               color='white', ha='right', va='top', fontsize=18,
               bbox=dict(facecolor='black', edgecolor='none', pad=2))
    lower.text(.99, .96, '200 ms/div', transform=lower.transAxes,
               color='white', ha='right', va='top', fontsize=18,
               bbox=dict(facecolor='black', edgecolor='none', pad=2))
    lower.text(.48, .79, '8 A', color='white', ha='center', fontsize=24)
    lower.text(.10, .43, '2 A', color='white', ha='center', fontsize=24)
    lower.text(.88, .43, '2 A', color='white', ha='center', fontsize=24)
    # Plateau amplitudes are user-supplied.
    output.parent.mkdir(parents=True, exist_ok=True)
    for extension in ('png', 'svg', 'pdf'):
        fig.savefig(output.with_suffix('.' + extension), dpi=300, facecolor='white')
    plt.close(fig)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--current-probe-mv-per-a', type=float, default=10)
    args = parser.parse_args()
    main(current_probe_v_per_a=args.current_probe_mv_per_a / 1000)
