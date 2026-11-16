import sys,time
sys.path.insert(0,'tools')
from console import Board,OPCODES
b=Board('COM6')
try:
 b.send(OPCODES['stop']);time.sleep(.5)
 print(b.summary())
 b.send(OPCODES['clearfault']);time.sleep(.5)
 print(b.summary())
finally:b.close()
