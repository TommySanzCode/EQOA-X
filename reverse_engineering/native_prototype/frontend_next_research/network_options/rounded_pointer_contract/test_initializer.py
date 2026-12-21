"""Actual stCore constructor, initialized guard, and first/final table stores."""
from pathlib import Path
import json
from original_runner import Machine,SampleComplete
HERE=Path(__file__).resolve().parent;GUARD=0x50a7f0-0x7944;TABLE=0x10cd6d0
m=Machine();assert m.load(0x1c28b0+0x48,4)==0x14d314
rows=[]
for guard in(1,9):
    m.store(GUARD,4,guard);m.store(TABLE,4,0x12345678)
    _,count=m.invoke(0x14d314)
    assert m.load(GUARD,4)==guard and m.load(TABLE,4)==0x12345678
    rows.append(dict(case='already_initialized',guard=guard,instructions=count))
m.store(GUARD,4,0);m.stop_store=TABLE
try:m.invoke(0x14d314)
except SampleComplete:pass
else:raise AssertionError('Missing first table write')
assert m.load(TABLE,4)==0 and m.load(GUARD,4)==0 and m.r[17]==1
rows.append(dict(case='uninitialized_constructor_first_store',instructions=m.steps))
m.stop_store=GUARD;m.r[17]=16384
try:m.invoke(0x14edc4)
except SampleComplete:pass
else:raise AssertionError('Missing final guard write')
assert m.load(TABLE+16384*4,4)==0x3f7fffff and m.load(GUARD,4)==1 and m.r[17]==16385
rows.append(dict(case='last_iteration_sets_guard_after_table',instructions=m.steps))
report=dict(status='passed',cases=len(rows),original_instructions=sum(r['instructions']for r in rows),rows=rows,
    class_address='001c28b0',constructor_field='0x48',constructor='0014d314',initializer='0014eda8',guard=f'{GUARD:08x}',table=f'{TABLE:08x}',
    scope='Original class constructor and guard paths; controlled stops occur after actual first table/final guard stores. Final iteration entered directly with index16384. The full16385-iteration loop is not executed here.')
(HERE/'initializer_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','cases','original_instructions')}))
