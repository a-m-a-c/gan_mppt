import json
from pathlib import Path
p=Path('captures/20261106-194248-015485_measure_mppt_profile/scope_edge_measurements.json')
d=json.loads(p.read_text())
d['valid_for_reporting']=False
d['limitation']='Initial BYTE waveform transfer has 16.67 mV quantization, too coarse for reliable 10/90 percent crossings. Higher-resolution WORD transfer timed out and scope USB stopped responding. Do not use the preliminary edge times.'
p.write_text(json.dumps(d,indent=2))
