import json
from pathlib import Path
p=Path('captures/20261106-184928-118674_measure_mppt_profile');r=json.loads((p/'run.json').read_text());m=json.loads((p/'measure.json').read_text());sc=json.loads((p/'scope.json').read_text());print('trigger relative',sc['trigger_requested_monotonic_s']-m['host_origin_monotonic_s'],'profile on',r['profile']['output_enabled_s'],'off',r['profile']['output_off_s'])
