import pyvisa
r=pyvisa.ResourceManager();s=r.open_resource('USB0::0x05FF::0x1023::LCRY3701N12706::INSTR',timeout=5000,write_termination='\n',read_termination='\n')
s.write('VBS "app.Acquisition.Horizontal.SampleMode = Chr(82) & Chr(101) & Chr(97) & Chr(108) & Chr(84) & Chr(105) & Chr(109) & Chr(101)"')
for q in ['VBS? "return=app.Acquisition.Horizontal.SampleMode"','VBS? "return=app.Math.F1.Zoom.HorScale"','VBS? "return=app.Math.F1.Zoom.HorOffset"','VBS? "return=app.Math.F1.Zoom.VerScale"','VBS? "return=app.Math.F1.Zoom.VerOffset"','CMR?','EXR?']:
 print(q,s.query(q).strip(),flush=True)
s.close();r.close()
