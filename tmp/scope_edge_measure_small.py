import sys,struct,json
from pathlib import Path
import numpy as np
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
folder=Path('captures/20261106-194248-015485_measure_mppt_profile')
s=WaveSurfer.open()
try:
 assert s.query('TRMD?')=='STOP'
 s.instrument.timeout=30000
 s.instrument.write('CFMT DEF9,WORD,BIN')
 s.instrument.write('WFSU SP,100,NP,10001,FP,0')
 s.instrument.write('F1:WF? ALL')
 s.instrument.read_termination=None
 b=s.instrument.read_raw()
 d=b[b.index(b'WAVEDESC'):]
 (folder/'F1_waveform.trc').write_bytes(d)
 endian='<' if struct.unpack_from('<h',d,34)[0]==1 else '>'
 def num(fmt,off):return struct.unpack_from(endian+fmt,d,off)[0]
 start=sum(num('i',o) for o in [36,40,44,48,52,56])
 n=num('i',116);dt=num('f',176)*max(1,num('i',136));t0=num('d',180)
 dtype='i1' if num('h',32)==0 else endian+'i2'
 y=np.frombuffer(d,dtype=dtype,count=n,offset=start).astype(float)*num('f',156)-num('f',160)
 t=t0+np.arange(n)*dt
 low=float(np.median(y[(t>5.8)&(t<6.05)]));high=float(np.median(y[(t>6.4)&(t<6.9)]))
 levels=[low+.1*(high-low),low+.9*(high-low)]
 def cross(level,a,z,rise):
  ids=np.where((t[:-1]>a)&(t[:-1]<z)& ((y[:-1]<level)&(y[1:]>=level) if rise else (y[:-1]>level)&(y[1:]<=level)))[0]
  if not len(ids):raise ValueError('No crossing')
  i=int(ids[0]);return float(t[i]+dt*(level-y[i])/(y[i+1]-y[i]))
 rise=[cross(v,6.1,6.3,True) for v in levels]
 fall=[cross(v,7.08,7.3,False) for v in levels[::-1]]
 result=dict(n=n,dt=dt,t0=t0,low_v=low,high_v=high,levels_v=levels,rise_times_s=rise,fall_times_s=fall,rise_ms=1000*(rise[1]-rise[0]),fall_ms=1000*(fall[1]-fall[0]),method='Median plateaus at 5.8..6.05 s and 6.4..6.9 s; first directed 10/90 percent crossings of filtered F1, linearly interpolated.')
 (folder/'scope_edge_measurements.json').write_text(json.dumps(result,indent=2))
 print(json.dumps(result,indent=2))
finally:
 s.instrument.write('WFSU SP,0,NP,0,FP,0')
 s.close()



