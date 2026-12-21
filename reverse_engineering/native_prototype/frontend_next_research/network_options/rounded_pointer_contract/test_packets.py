"""Original outer and edge packet words, including the separate edge ABE flag."""
from pathlib import Path
import itertools,json
from original_runner import Machine
HERE=Path(__file__).resolve().parent;OBJ=0x2100000
rows=[];steps=checks=0
for entry,blend,context in itertools.product((0x167710,0x16798c),(0,1),(0,1)):
    m=Machine((0x167710,0x167e6c),(0x16fbf4,0x16fc4c),(0x1701c8,0x170370),(0x170518,0x1705dc))
    m.zero(OBJ,0x6000);m.store(OBJ+0x5dc,4,1-blend);m.store(OBJ+0x5ee4,4,blend);m.store(0x5036fc,4,context)
    table={};p=0x1c819a
    while m.load(p,1)!=255:
        key=m.load(p,1);count=m.load(p+1,1);table[key]=p;p+=2+count*3
    def api(a):
        assert a==0x170370,hex(a);key=m.r[4]&127;assert key in table;m.r[2]=table[key];m.events.append(key)
    m.api=api;_,count=m.invoke(entry,OBJ);steps+=count
    if entry==0x167710:offsets=[0x1aa0+c*0xe80+b*0x260 for c,b in itertools.product(range(4),range(3))];vertices=18
    else:offsets=[0x54a0+s*0x280 for s in range(4)];vertices=8
    expected=[(0,0x10c|(blend<<6)|(context<<9))]+[(reg,0)for _ in range(vertices)for reg in(1,5)]
    for offset in offsets:
        pairs=[(m.load(OBJ+offset+16+i*16+8,8),m.load(OBJ+offset+16+i*16,8))for i in range(1+2*vertices)]
        assert pairs==expected,(hex(entry),hex(offset),pairs,expected)
        assert(m.load(OBJ+offset,8),m.load(OBJ+offset+8,8))==(0x1000000000008000|len(expected),14)
        checks+=len(pairs)*2+2
    rows.append(dict(entry=f'{entry:08x}',edge_blend=blend,unrelated_primary_blend=1-blend,context=context,
        offsets=offsets,vertices=vertices,pairs=expected,instructions=count))
report=dict(status='passed',cases=len(rows),compared_fields=checks,original_instructions=steps,rows=rows,
    scope='Actual packet writers with source GS metadata-table lookup supplied exactly. Edge PRIM ABE comes from5ee4, independently of center5dc. This proves kind4/Gouraud/untextured register words; no GS execution or bank scheduling claim.')
(HERE/'packet_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','cases','compared_fields','original_instructions')}))
