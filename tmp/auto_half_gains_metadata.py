import json,hashlib
from pathlib import Path
folder=Path('captures/20261107-113609-211080_auto_profile')
(folder/'controller_comparison.json').write_text(json.dumps(dict(mode='auto',kp=.001,ki=.15,previous_kp=.002,previous_ki=.3,telemetry_period_ms=40,po_minimum_period_ms=100,baseline='20261107-113114-755466_auto_profile',release_elf_sha256=hashlib.sha256(Path('firmware/build/Release/gan_mppt_firmware.elf').read_bytes()).hexdigest()),indent=2))
p=Path('tmp/auto_scope_pulse_zoom_v2.py')
Path('tmp/auto_scope_half_gains_zoom.py').write_text(p.read_text(encoding='utf-8-sig').replace('20261107-113114-755466','20261107-113609-211080'))
