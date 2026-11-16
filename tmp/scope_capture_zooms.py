import sys,time,json
from pathlib import Path
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
folder=Path(sys.argv[1])
s=WaveSurfer.open()
try:
 if s.query('TRMD?') != 'STOP':
  raise RuntimeError('Expected the completed, stopped run')
 views=[]
 for name,scale,center in [('scope_pulse_zoom',0.2,6.7),('scope_rise_zoom',0.02,6.2),('scope_fall_zoom',0.02,7.2)]:
  for prop,val in [('HorScale',scale),('HorCenter',center),('VerScale',0.02),('VerCenter',0.04)]:
   s.instrument.write(f'VBS "app.Math.F1.Zoom.{prop} = {val}"')
  time.sleep(10)
  settings={p:s.query(f'VBS? "return=app.Math.F1.Zoom.{p}"') for p in ['HorScale','HorCenter','VerScale','VerCenter']}
  s.instrument.write('HCSU DEV,PNG,DEST,REMOTE,AREA,DSOWINDOW')
  s.instrument.write('SCDP')
  s.instrument.read_termination=None
  raw=s.instrument.read_raw()
  s.instrument.read_termination='\n'
  start=raw.index(b'\x89PNG\r\n\x1a\n');end=raw.index(b'IEND\xaeB`\x82',start)+8
  (folder/(name+'.png')).write_bytes(raw[start:end])
  views.append({'file':name+'.png','F1_zoom':settings})
  print(name,settings,flush=True)
 (folder/'scope_zoom.json').write_text(json.dumps({'views':views,'note':'Same stopped acquisition as scope.png. Only F1 time axis is zoomed; top grid remains full record. Two ERes passes soften fast edges.'},indent=2))
finally:s.close()
