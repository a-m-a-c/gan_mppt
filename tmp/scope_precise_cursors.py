import sys,time,json
from pathlib import Path
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
p=Path('captures/20261106-194248-015485_measure_mppt_profile');m=json.loads((p/'scope_edge_measurements.json').read_text());s=WaveSurfer.open()
try:
 for edge in ['rise','fall']:
  for i,t in enumerate(m[edge+'_times_s'],1):
   s.instrument.write(f'VBS "app.Cursors.XPos{i} = {t}"')
   print(edge,i,s.query(f'VBS? "return=app.Cursors.XPos{i}"'),flush=True)
  time.sleep(3)
  s.instrument.write('HCSU DEV,PNG,DEST,REMOTE,AREA,DSOWINDOW');s.instrument.write('SCDP')
  s.instrument.read_termination=None;b=s.instrument.read_raw();s.instrument.read_termination='\n'
  (p/f'scope_pulse_{edge}_cursors.png').write_bytes(b[b.index(b'\x89PNG'):])
finally:s.close()
