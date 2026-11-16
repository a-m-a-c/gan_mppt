import sys,struct
from pathlib import Path
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
s=WaveSurfer.open()
try:
 for c in ['C1','C2']:
  s.instrument.write(c+':WF? ALL');s.instrument.read_termination=None;b=s.instrument.read_raw();s.instrument.read_termination='\n';k=b.index(b'WAVEDESC');d=b[k:];endian='<' if struct.unpack('<h',d[34:36])[0]==1 else '>'
  def num(fmt,off):return struct.unpack_from(endian+fmt,d,off)[0]
  n=num('i',116);size=num('i',36);gain=num('f',156);offset=num('f',160);dt=num('f',176);t0=num('d',180)
  print(c,'n',n,'gain',gain,'offset',offset,'dt',dt,'t0',t0,'t1',t0+n*dt,flush=True)
  print(c,s.query(c+':PAVA? MIN'),s.query(c+':PAVA? MAX'),flush=True)
finally:s.close()
