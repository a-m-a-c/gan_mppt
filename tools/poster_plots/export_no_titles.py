"""Export title-free poster variants without overwriting the originals."""
import importlib.util
from pathlib import Path

import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / 'output/no_titles'


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(current_probe_v_per_a=0.01):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    tracking = load('01_iv_tracking')
    for power, name in [(False, '01_iv_tracking'), (True, '01_pv_tracking')]:
        fig = tracking.make_figure(tracking.DEFAULT_CSV,
                                   tracking.ROOT / 'captures/measure_iv_curves', power=power)
        fig._suptitle.remove()
        for extension in ('png', 'svg', 'pdf'):
            fig.savefig(OUTPUT / (name + '.' + extension), dpi=300, facecolor='white')
        plt.close(fig)
    plt.rcdefaults()
    load('09_mppt_cv_charge').main(OUTPUT / '09_mppt_cv_charge', show_title=False)
    plt.rcdefaults()
    load('10_current_step').main(OUTPUT / '10_current_step', show_title=False,
                                current_probe_v_per_a=current_probe_v_per_a)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--current-probe-mv-per-a', type=float, default=10)
    args = parser.parse_args()
    main(args.current_probe_mv_per_a / 1000)
