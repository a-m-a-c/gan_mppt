import pyvisa,json
r=pyvisa.ResourceManager();print(r.list_resources());s=r.open_resource('USB0::0x05FF::0x1023::LCRY3701N12706::INSTR',timeout=5000,write_termination='\n',read_termination='\n')
for q in ['*IDN?','TRMD?','C4:ATTN?','C4:VDIV?','C4:OFST?','C4:CPL?','C4:TRA?','VBS? "return=app.Acquisition.C4.ProbeName"','VBS? "return=app.Acquisition.Horizontal.SampleMode"']:
 try: print(q,s.query(q).strip(),flush=True)
 except Exception as e: print(str(e),flush=True)
s.close();r.close()
