"""Every original pane packet-enable combination and opposite-bank routing."""
from pathlib import Path
import json
from original_runner import Machine
HERE=Path(__file__).resolve().parent
OBJ=0x2100000;m=Machine((0x1669c8,0x166bac))
OFFSETS=(0x910,0x1a90,0x2910,0x3790,0x4610,0x5490,0x5710,0x5990,0x5c10)
STRIDES=(0x8c0,0x740,0x740,0x740,0x740,0x140,0x140,0x140,0x140)
FLAGS=(0x5ef8,0x5ee8,0x5eec,0x5ef0,0x5ef4,0x5ed4,0x5ed8,0x5edc,0x5ee0)
rows=[];steps=checks=0
for bank in(0,1):
    for mask in range(512):
        m.zero(OBJ,0x6000);m.store(OBJ+0x4ec,4,bank);m.events=[]
        for i,off in enumerate(FLAGS):m.store(OBJ+off,4,(-1 if mask&1 else 1)if mask&(1<<i)else 0)
        def api(a):
            if a==0x14b6c8:m.events.append(('primitive',m.r[4]))
            elif a==0x171828:m.events.append(('packet',m.r[4]-OBJ))
            else:raise AssertionError(hex(a))
        m.api=api;_,count=m.invoke(0x1669c8,OBJ);steps+=count
        expected=[('primitive',OBJ)]+[('packet',off+(bank^1)*stride)for i,(off,stride)in enumerate(zip(OFFSETS,STRIDES))if mask&(1<<i)]
        assert m.events==expected,(bank,mask,m.events,expected);checks+=len(expected)
        rows.append(dict(bank=bank,mask=mask,events=m.events))
report=dict(status='passed',cases=len(rows),compared_events=checks,original_instructions=steps,rows=rows,
    scope='Whole original pane draw callback, all512 enable combinations andboth banks. Primitive callback and actual packet enqueuing are recorded services. Nonzero values including-1 draw; no vertices or pixels emitted by these boundaries.')
(HERE/'draw_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','cases','compared_events','original_instructions')}))
