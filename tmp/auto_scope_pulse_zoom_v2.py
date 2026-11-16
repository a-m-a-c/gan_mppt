import sys,time,json
from pathlib import Path
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
folder=Path('captures/20261107-113114-755466_auto_profile')
s=WaveSurfer.open()
try:
 assert s.query('TRMD?')=='STOP','Expected stopped acquisition'
 for q in ['C3:PAVA? MIN','C3:PAVA? MAX','C3:TRA?']:
  print(q,s.query(q),flush=True)
 for cmd in ['C3:TRA ON','C3:VDIV 1V','C3:OFST -49V']:
  s.instrument.write(cmd)
 for prop,val in [('HorScale',.2),('HorCenter',6.7),('VerScale',.02),('VerCenter',.04)]:
  s.instrument.write(f'VBS "app.Math.F1.Zoom.{prop} = {val}"')
 time.sleep(10)
 settings={q:s.query(q) for q in ['C3:TRA?','C3:VDIV?','C3:OFST?','CMR?','EXR?']}
 s.instrument.write('HCSU DEV,PNG,DEST,REMOTE,AREA,DSOWINDOW')
 s.instrument.write('SCDP');s.instrument.read_termination=None
 raw=s.instrument.read_raw();start=raw.index(b'\x89PNG\r\n\x1a\n');end=raw.index(b'IEND\xaeB`\x82',start)+8
 (folder/'scope_pulse_zoom.png').write_bytes(raw[start:end])
 (folder/'scope_pulse_zoom.json').write_text(json.dumps(dict(settings=settings,F1_seconds_per_div=.2,F1_center_s=6.7,note='Same stopped acquisition; F1 pulse zoom, C3 output voltage in full-record overview.'),indent=2))
 print(settings,flush=True)
finally:s.close()

