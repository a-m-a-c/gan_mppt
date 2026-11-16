"""Presentation copies of poster plots 07/08 with all text twice its original size."""
import importlib.util
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.text import Text

HERE = Path(__file__).resolve().parent

for name in ('07_independent_mppt', '08_shading_recovery'):
    spec = importlib.util.spec_from_file_location(name, HERE / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fig, report = module.make_figure(module.DEFAULT_CAPTURE)
    for item in list(fig.texts):
        if item.get_position()[1] < .1:
            item.remove()
    fig.canvas.draw()
    for item in fig.findobj(match=Text):
        item.set_fontsize(item.get_fontsize() * 2)
    # Extra canvas space keeps the larger legends and five-panel labels readable.
    fig.set_size_inches(12, 12)
    if name.startswith('07'):
        fig.subplots_adjust(left=.13, right=.97, bottom=.25, top=.88)
    else:
        fig.subplots_adjust(left=.15, right=.97, bottom=.17, top=.88, hspace=.23)
    output = HERE / 'output' / f'ens_pres_{name}'
    for extension in ('png', 'svg'):
        fig.savefig(output.with_suffix('.' + extension), dpi=300, facecolor='white')
    report.update(text_scale=2, figure_inches=[12, 12], source_plot=name,
                  footer_notes=False)
    output.with_suffix('.json').write_text(json.dumps(report, indent=2) + '\n')
    plt.close(fig)
    print(output)
