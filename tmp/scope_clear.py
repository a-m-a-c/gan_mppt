import pyvisa
m=pyvisa.ResourceManager()
r=m.open_resource('USB0::0x05FF::0x1023::LCRY3701N12706::INSTR',timeout=10000,read_termination='\n',write_termination='\n')
try:
 r.clear()
 print(r.query('*IDN?'),flush=True)
 print(r.query('CFMT?'),flush=True)
 print(r.query('CMR?'),flush=True)
finally:r.close();m.close()
