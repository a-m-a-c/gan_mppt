import sys
sys.path.insert(0,'tools')
from wavesurfer import WaveSurfer
from sps5162x import SPS5162X
with SPS5162X.open() as supply:
 print('PSU opened:',supply.identity)
 scope=WaveSurfer.open(manager=supply._manager)
 try:
  print('Scope opened:',scope.query('*IDN?'))
  print('PSU output enabled:',supply.readback().output_enabled)
 finally:
  scope.close()
 print('PSU still readable after scope close:',supply.readback().output_enabled)
print('Both closed cleanly; no output settings changed')
