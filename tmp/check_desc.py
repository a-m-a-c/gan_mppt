import struct,numpy as np
from pathlib import Path
d=Path('captures/20261106-194248-015485_measure_mppt_profile/F1_waveform.trc').read_bytes()
e='<' if struct.unpack_from('<h',d,34)[0]==1 else '>'
for f,o in [('h',32),('h',34),('i',36),('i',60),('i',116),('i',124),('i',128),('f',156),('f',160),('f',164),('f',168),('h',172)]:print(o,struct.unpack_from(e+f,d,o)[0])
print('length',len(d))
