import sys,json,csv
from pathlib import Path
from threading import Event
sys.path.insert(0,str(Path('tools').resolve()))
import measure
from sps5162x import SPS5162X
with SPS5162X.open() as supply:
 assert not supply.readback().output_enabled
 result=measure.record('COM6',3,Path('tmp/efficiency_mode_smoke_v2/measure.csv'),command='efficiency',start_event=Event(),make_plots=False)
 assert not supply.readback().output_enabled
rows=list(csv.DictReader(Path('tmp/efficiency_mode_smoke_v2/measure.csv').open()))
assert result['end_received'] and not result['fault'] and not result['restore_failed']
assert all(r['switching']=='False' and int(r['flags']) & measure.EFFICIENCY for r in rows)
assert 24<result['received_rate_hz']<26
print(json.dumps(result,indent=2))

