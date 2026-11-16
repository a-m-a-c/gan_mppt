import pyvisa
r=pyvisa.ResourceManager();s=r.open_resource('USB0::0x05FF::0x1023::LCRY3701N12706::INSTR',timeout=5000,write_termination='\n',read_termination='\n')
for q in ['F1:DEF?','F1:VDIV?','F1:OFST?','VBS? "return=app.Math.F1.Operator1"','VBS? "return=app.Math.F1.Source1"','VBS? "return=app.Math.F1.Source2"','VBS? "return=app.Acquisition.Horizontal.SampleMode"','VBS? "return=app.Acquisition.Horizontal.RollMode"']:
 try: print(q,s.query(q).strip())
 except Exception as e: print(q,str(e))
s.close();r.close()
