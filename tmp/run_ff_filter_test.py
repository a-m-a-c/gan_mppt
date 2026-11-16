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

label = sys.argv[1]
assert label in ['baseline_before', 'ma5', 'baseline_after']
source = Path('firmware/Src/app/modes/mode_single_channel_mppt_cv.c')
backup = Path('tmp/ff_filter_original.c')
if not backup.exists():
    backup.write_bytes(source.read_bytes())
source.write_bytes(Path('tmp/ff_filter_ma5.c').read_bytes() if label == 'ma5' else backup.read_bytes())
subprocess.run(['cmake','--build','--preset','Release'],cwd='firmware',check=True)
if label == 'ma5':
    subprocess.run([sys.executable,'-m','unittest','discover','-s','tools/tests','-p','test_mppt_cv.py'],check=True)
with SPS5162X.open() as supply:
    supply.set_output(False)
with serial.Serial('COM6',console.BAUD,timeout=.1,write_timeout=1) as link:
    link.write(console.encode(console.OPCODES['stop']))
    link.flush()
subprocess.run(['STM32_Programmer_CLI','-c','port=SWD','-w','firmware/build/Release/gan_mppt_firmware.elf','-v','-rst'],check=True)
reference = CvReference(45.5)
with SPS5162X.open(max_current_a=4,max_voltage_v=35) as supply:
    result = runner.capture(supply,'COM6',[CurrentStep(0,4),CurrentStep(15,2),CurrentStep(20,4)],
        output_dir=Path('captures/cv_test/feedforward_filter_test')/label,
        voltage_limit_v=35,final_hold_s=70,capture_command='mppt_cv',
        command_queue=reference.queue,startup_ready=reference.ready,
        on_measurement_sample=reference.sample,on_diagnostic=reference.diagnostic,make_plots=False)
result.update(test_label=label,target_mv=45500,kp=.004,ki=.60,input_kp=.004,input_ki=.60,
    feedforward_filter='causal 5 fresh control samples, reset on start or >3 ms gap' if label=='ma5' else 'none',
    firmware_sha256=hashlib.sha256(Path('firmware/build/Release/gan_mppt_firmware.elf').read_bytes()).hexdigest(),
    firmware_verified=True,switching_observed=reference.switching)
result['complete'] &= reference.switching
Path(result['folder'],'run.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:result[k] for k in ['folder','complete','output_off_confirmed','data_quality']},indent=2),flush=True)
raise SystemExit(0 if result['complete'] and result['output_off_confirmed'] else 1)
