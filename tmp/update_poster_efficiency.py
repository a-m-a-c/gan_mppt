from pathlib import Path
p=Path('tools/poster_plots/02_conversion_efficiency.py')
s=p.read_text(encoding='utf-8-sig').replace('measured conversion efficiency for continuous source ramps.','measured conversion efficiency for the fixed-voltage staircase.').replace('Uses existing 5 s averages','Uses existing 1 s settled averages').replace('continuous/20261107-095250-460885_measure_mppt_profile','staircase/20261107-111302-749560_measure_efficiency').replace('PV input power (W)','Input power (W)')
p.write_text(s,encoding='utf-8')
