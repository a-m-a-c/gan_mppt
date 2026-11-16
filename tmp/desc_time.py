from pathlib import Path
import struct
b=Path('captures/20261106-194248-015485_measure_mppt_profile/F1_waveform.trc').read_bytes()
for fmt,o in [('i',132),('i',136),('f',176),('d',180)]:print(o,struct.unpack_from('<'+fmt,b,o)[0])
