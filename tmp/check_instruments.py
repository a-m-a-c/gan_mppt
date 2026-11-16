import pyvisa
r=pyvisa.ResourceManager()
for name in r.list_resources('USB?*::INSTR'):
 print('Checking',name,flush=True)
 s=r.open_resource(name,timeout=3000,read_termination='\n',write_termination='\n')
 try:print(s.query('*IDN?').strip(),flush=True)
 except Exception as e:print(type(e).__name__,str(e),flush=True)
 finally:s.close()
r.close()
