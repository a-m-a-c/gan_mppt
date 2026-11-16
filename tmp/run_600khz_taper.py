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

label='target_47p5V_600kHz_taper_0p5A'
subprocess.run(['cmake','--build','--preset','Release'],cwd='firmware',check=True)
subprocess.run([sys.executable,'-m','unittest','discover','-s','tools/tests','-p','test_mppt_cv.py'],check=True)
with SPS5162X.open() as supply:
    supply.set_output(False)
with serial.Serial('COM6',console.BAUD,timeout=.1,write_timeout=1) as link:
    link.write(console.encode(console.OPCODES['stop']))
    link.flush()
subprocess.run(['STM32_Programmer_CLI','-c','port=SWD','-w','firmware/build/Release/gan_mppt_firmware.elf','-v','-rst'],check=True)

import measure_mppt_cv as cv
stop_file=Path('tmp/stop_600khz_capture')
assert not stop_file.exists()
original_sample=cv.CvReference.sample
def sample(self,row):
    original_sample(self,row)
    if stop_file.exists():
        self.finish_reason='operator_stop'
        self.finish.set()
cv.CvReference.sample=sample
result=cv.capture('COM6',3570,47.5,Path('captures/mppt_cv_test')/label,current=8,after_cv=1200,stop_current=.5,make_plots=False)
result.update(pwm_frequency_hz=600000,frequency_verification="build configuration and verified flash; not scope measured",firmware_sha256=hashlib.sha256(Path('firmware/build/Release/gan_mppt_firmware.elf').read_bytes()).hexdigest(),firmware_verified=True)
Path(result['folder'],'run.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:result[k] for k in ['folder','complete','output_off_confirmed','data_quality','cv_entry_s','stop_reason']},indent=2),flush=True)
raise SystemExit(0 if result['complete'] and result['output_off_confirmed'] else 1)
