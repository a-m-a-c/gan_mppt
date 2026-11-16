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

label = 'cv_feedback_5ms'
subprocess.run(['cmake','--build','--preset','Release'],cwd='firmware',check=True)
subprocess.run([sys.executable,'-m','unittest','discover','-s','tools/tests','-p','test_mppt_cv.py'],check=True)
with SPS5162X.open() as supply:
    supply.set_output(False)
with serial.Serial('COM6',console.BAUD,timeout=.1,write_timeout=1) as link:
    link.write(console.encode(console.OPCODES['stop']))
    link.flush()
subprocess.run(['STM32_Programmer_CLI','-c','port=SWD','-w','firmware/build/Release/gan_mppt_firmware.elf','-v','-rst'],check=True)
reference = CvReference(46.0)
with SPS5162X.open(max_current_a=4,max_voltage_v=35) as supply:
    result = runner.capture(supply,'COM6',[CurrentStep(0,4),CurrentStep(15,2),CurrentStep(20,4)],
        output_dir=Path('captures/cv_test/handover_fix')/label,
        voltage_limit_v=35,final_hold_s=70,capture_command='mppt_cv',
        command_queue=reference.queue,startup_ready=reference.ready,
        on_measurement_sample=reference.sample,on_diagnostic=reference.diagnostic,make_plots=False)
result.update(test_label=label,target_mv=46000,kp=.002,ki=.30,input_kp=.004,input_ki=.60,
    feedforward_filter='causal 5 fresh control samples, reset on start or >3 ms gap',
    firmware_sha256=hashlib.sha256(Path('firmware/build/Release/gan_mppt_firmware.elf').read_bytes()).hexdigest(),
    cv_feedback_filter='5 ms low-pass; raw overshoot bypass',firmware_verified=True,switching_observed=reference.switching)
result['complete'] &= reference.switching
Path(result['folder'],'run.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:result[k] for k in ['folder','complete','output_off_confirmed','data_quality']},indent=2),flush=True)
raise SystemExit(0 if result['complete'] and result['output_off_confirmed'] else 1)
