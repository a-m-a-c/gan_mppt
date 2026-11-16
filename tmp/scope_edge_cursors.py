import sys,time,json
from pathlib import Path
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
folder=Path('captures/20261106-194248-015485_measure_mppt_profile')
m=json.loads((folder/'scope_edge_measurements.json').read_text())
s=WaveSurfer.open()
try:
 assert s.query('TRMD?')=='STOP'
 s.instrument.write('VBS \'app.Cursors.Type = "BothRel"\'')
 views=[]
 for name,scale,center,edge in [('scope_rise_10_90',0.01,6.15,'rise'),('scope_fall_90_10',0.01,7.14,'fall'),('scope_pulse_rise_cursors',0.2,6.7,'rise'),('scope_pulse_fall_cursors',0.2,6.7,'fall')]:
  for p,v in [('HorScale',scale),('HorCenter',center),('VerScale',0.02),('VerCenter',0.04)]:
   s.instrument.write(f'VBS "app.Math.F1.Zoom.{p} = {v}"')
  time.sleep(4)
  t1,t2=m[edge+'_times_s'];lo,hi=m['levels_v']
  x1=(t1-center)/scale+5;x2=(t2-center)/scale+5
  s.instrument.write(f'F1:CRST HREF,{x1:.8f},HDIF,{x2:.8f},VREF,{(lo-0.04)/0.02:.8f},VDIF,{(hi-0.04)/0.02:.8f}')
  time.sleep(3)
  positions=s.query('F1:CRST?')
  s.instrument.write('HCSU DEV,PNG,DEST,REMOTE,AREA,DSOWINDOW');s.instrument.write('SCDP')
  s.instrument.read_termination=None;raw=s.instrument.read_raw();s.instrument.read_termination='\n'
  start=raw.index(b'\x89PNG');end=raw.index(b'IEND\xaeB`\x82',start)+8
  (folder/(name+'.png')).write_bytes(raw[start:end])
  views.append(dict(file=name+'.png',positions=positions,seconds_per_div=scale,center_s=center))
  print(name,positions,flush=True)
 m['cursor_views']=views
 m['note']='Measured on twice-ERes-filtered F1; 200 us exported sample spacing; first directed crossings, sensitive to residual ripple. Scope cursor readout may round positions.'
 (folder/'scope_edge_measurements.json').write_text(json.dumps(m,indent=2))
finally:s.close()
