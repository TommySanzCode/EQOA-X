from pathlib import Path
import json
from original import Machine,STATE,RENDERER
from navigation_model import flt
HERE=Path(__file__).resolve().parent
font=(HERE.parent/'font_recovery/assets/JAPANESE.PF').read_bytes()
rows=[]
for text,scale in [(b'Network Settings',0x3f1930bd),(b'Add Setting',0x3f2e147a),(b'Edit Setting',0x3f2e147a),(b'Delete Setting',0x3f2e147a),(b'Test Connection ',0x3f2e147a)]:
    m=Machine(font);m.setup()
    bounds,n=m.measure(text,scale)
    rows.append(dict(text=text.decode(),scale=f'{scale:08x}',bounds=[flt(v)for v in bounds],instructions=n,
        position=[flt(m.load(RENDERER+0x320+4*i,4))for i in range(4)]))
report=dict(rows=rows)
(HERE/'probe.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
