import sys
import json
import hashlib
import subprocess
from pathlib import Path
sys.path.insert(0, str(Path('tools').resolve()))
import console
import serial
from sps5162x import SPS5162X
from current_profile import CurrentStep
from measure_mppt_cv import CvReference
import measure_mppt_profile as runner

label = 'settle_46V'
from measure_mppt_cv import capture
result = capture('COM6',600,46.0,Path('captures/cv_test/filtered_pi_tuning/settle_46V'),current=4,after_cv=15,make_plots=False)
result.update(test_label=label,target_mv=46000,kp=.002,ki=.30,input_kp=.004,input_ki=.60,
    feedforward_filter='causal 5 fresh control samples, reset on start or >3 ms gap',
    firmware_sha256=hashlib.sha256(Path('firmware/build/Release/gan_mppt_firmware.elf').read_bytes()).hexdigest(),
    firmware_verified=True,switching_observed=result['switching_observed'])
result['complete'] &= result['switching_observed']
Path(result['folder'],'run.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:result[k] for k in ['folder','complete','output_off_confirmed','data_quality']},indent=2),flush=True)
raise SystemExit(0 if result['complete'] and result['output_off_confirmed'] else 1)
