import sys,time
sys.path.insert(0,'tools')
import console
b=console.Board('COM6')
try:
 b.send(console.OPCODES['stop']);time.sleep(.6)
 with b.lock:r=dict(b.latest)
 assert all(r.get(names[4])==0 for names in console.CHANNEL_FIELDS.values()),'PWM duty not zero'
 assert all(r.get(names[1]) is not None and abs(r[names[1]])<500 for names in console.CHANNEL_FIELDS.values()),'Non-idle input current'
 print(b.summary())
finally:b.close()
