from pathlib import Path
p=Path('tools/tests/test_solar_five.py');s=p.read_text().replace("if data[0]==console.OPCODES['solar_five']:self.phase=1", "if data[0] in (console.OPCODES['solar_five'],console.OPCODES['solar_selected']):self.phase=1\n    if data[0]==console.OPCODES['stop'] and self.outcome=='selected' and self.phase>0:self.phase=7")
s=s.replace("((31 if 1<=self.phase<=4 else 0)<<24)","(((1 if self.outcome=='selected' else 31) if 1<=self.phase<=4 else 0)<<24)")
s=s.replace("for outcome in ['done','fault','interrupt']:","for outcome in ['done','fault','interrupt','selected']:")
s=s.replace("result=solar.capture('MOCK',Path(d)/'capture',12,30,60)","result=solar.capture('MOCK',Path(d)/'capture',12,30,60,\n      channel_mask=1 if outcome=='selected' else 31,\n      on_row=(lambda r:r['phase']=='auto') if outcome=='selected' else None)")
s=s.replace("result['complete'],outcome=='done'", "result['complete'],outcome in ('done','selected')")
p.write_text(s)
