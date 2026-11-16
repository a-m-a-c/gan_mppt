import sys
from pathlib import Path
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
p=Path('captures/scope_c4_setup_20261106');p.mkdir(exist_ok=True)
s=WaveSurfer.open()
try:
 s.arm(11)
 s.instrument.write('FRTR')
 print(s.save_capture(p),flush=True)
finally:
 s.close()
