import sys,json,hashlib,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import measure_mppt_cv as cv
from sps5162x import SPS5162X
import serial,console
label=sys.argv[1]
settings={'baseline_before':(True,.004,.60),'ff_off':(False,.004,.60),'ff_off_half_pi':(False,.002,.30),'baseline_after':(True,.004,.60)}
ff,kp,ki=settings[label]
original=Path('tmp/cv_noise_baseline.c').read_text()
s=original
if not ff:
 s=s.replace('const float duty = PWM_DUTY_SCALE * (1.0f - vin_v * 1000.0f / target_mv);','const float duty = 0.0f; (void)vin_v; // Temporary feed-forward isolation test.')
s=s.replace('pi_init(&pi, 0.004f, 0.60f,',f'pi_init(&pi, {kp:.3f}f, {ki:.2f}f,')
Path('firmware/Src/app/modes/mode_single_channel_mppt_cv.c').write_text(s)
subprocess.run(['cmake','--build','--preset','Release'],cwd='firmware',check=True)
with SPS5162X.open() as supply:
 supply.set_output(False)
with serial.Serial('COM6',console.BAUD,timeout=.1,write_timeout=1) as link:
 link.write(console.encode(console.OPCODES['stop']));link.flush()
subprocess.run(['STM32_Programmer_CLI','-c','port=SWD','-w','firmware/build/Release/gan_mppt_firmware.elf','-v','-rst'],check=True)
r=cv.capture('COM6',90,45.5,Path('captures/cv_test/noise_investigation')/label,current=8,make_plots=False)
r.update(test_label=label,kp=kp,ki=ki,feedforward_enabled=ff,feedforward=r['feedforward'] if ff else 'disabled for isolation test',firmware_sha256=hashlib.sha256(Path('firmware/build/Release/gan_mppt_firmware.elf').read_bytes()).hexdigest(),firmware_verified=True)
Path(r['folder'],'run.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({k:r[k] for k in ['folder','complete','output_off_confirmed','data_quality']},indent=2),flush=True)
raise SystemExit(0 if r['complete'] and r['output_off_confirmed'] else 1)
