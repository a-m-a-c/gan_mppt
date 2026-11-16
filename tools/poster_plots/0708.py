"""Side-by-side poster panels at 39 x 22.5 cm with a shared channel key."""
import importlib.util
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.transforms import ScaledTranslation

HERE = Path(__file__).resolve().parent


def source(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.make_figure(module.DEFAULT_CAPTURE)


def main():
    first, report07 = source('07_independent_mppt')
    second, report08 = source('08_shading_recovery')
    plt.rcParams.update({'font.family': 'Arial', 'font.size': 24,
                         'axes.labelsize': 24, 'xtick.labelsize': 24,
                         'ytick.labelsize': 24, 'legend.fontsize': 24,
                         'svg.fonttype': 'none', 'pdf.fonttype': 42})
    fig = plt.figure(figsize=(39 / 2.54, 22.5 / 2.54))
    left = fig.add_axes([.085, .255, .365, .62])
    original = first.axes[0]
    for line in original.lines:
        left.plot(line.get_xdata(), line.get_ydata(), color=line.get_color(),
                  lw=1.8, label=line.get_label())
    for collection in original.collections:
        offsets = collection.get_offsets()
        left.scatter(offsets[:, 0], offsets[:, 1], s=18,
                     color=collection.get_facecolors(), linewidths=0, alpha=.5)
    left.set(xlim=(15, 25), ylim=(60, 120), xticks=[15, 17, 19, 21, 23, 25],
             yticks=[60, 80, 100, 120], xlabel='PV input voltage (V)',
             ylabel='PV input power (W)')
    handles, _ = left.get_legend_handles_labels()
    handles += [Line2D([], [], color='#596b80', lw=1.8, label='P–V sweep'),
                Line2D([], [], marker='o', ls='none', color='#253342',
                       ms=7, label='Tracked points')]
    fig.legend(handles=handles, loc='upper center', bbox_to_anchor=(.52, .135),
               ncol=4, frameon=False, columnspacing=.7, handlelength=1,
               handletextpad=.4, labelspacing=.3)
    grid = fig.add_gridspec(5, 1, left=.61, right=.975, bottom=.255, top=.875, hspace=.24)
    axes = []
    for i, original in enumerate(second.axes):
        ax = fig.add_subplot(grid[i], sharex=axes[0] if axes else None)
        axes.append(ax)
        line = original.lines[0]
        ax.plot(line.get_xdata(), line.get_ydata(), color=line.get_color(), lw=1.4)
        ax.set(xlim=(0, 120), ylim=(0, 170), yticks=[0, 160], xticks=[0, 40, 80, 120])
        label = ax.get_yticklabels()[1]
        label.set_transform(label.get_transform() +
                            ScaledTranslation(0, -6 / 72, fig.dpi_scale_trans))
        ax.tick_params(labelbottom=i == 4)
    axes[-1].set_xlabel('Time since auto command (s)')
    # Use the same tick-label width and label padding as the left axes.
    axes[2].set_ylabel('PV input power (W)', labelpad=left.yaxis.labelpad)
    fig.text(.27, .895, 'Independent MPPT',
             ha='center', va='bottom', fontsize=30, fontstyle='italic')
    fig.text(.79, .895, 'Shading Recovery',
             ha='center', va='bottom', fontsize=30, fontstyle='italic')
    for ax in [left, *axes]:
        ax.grid(color='#e6e9ed', lw=.7)
        ax.set_axisbelow(True)
    output = HERE / 'output/0708'
    for extension in ('png', 'svg', 'pdf'):
        fig.savefig(output.with_suffix('.' + extension), dpi=300, facecolor='white')
    output.with_suffix('.json').write_text(json.dumps(dict(
        width_cm=39, height_cm=22.5, reserved_bottom_cm=0,
        font='Arial', title_pt=30, labels_pt=24,
        panel07=report07, panel08=report08), indent=2) + '\n')
    plt.close('all')
    print(output)


if __name__ == '__main__':
    main()
