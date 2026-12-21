"""Original button's private pane/label construction and settled draw order."""
from pathlib import Path
import itertools,json
from original_runner import Machine
HERE=Path(__file__).resolve().parent
OBJ=0x2100000;PANE=0x2200000;LABEL=0x2300000
rows=[];steps=checks=0
for pressed,text in itertools.product((0,1),(0,0x2400000)):
    m=Machine(include=((0x161dbc,0x162394),(0x16f838,0x16f870)))
    m.zero(OBJ,0xa30);m.write(OBJ+0x58,b'button-name\0')
    values={0x91c:pressed,0x9f8:text,0x9fc:0x2500000,0x5a0:2880,0x5a4:160,0x5d4:0,0x5ac:4480,0x5b0:416,0x5dc:1,
        0x9d0:3,0x9f4:7,0x9b0:22,0x9e4:1,0x9e8:0,0x9ec:1,0x9f0:0,0x9d4:16,0x9d8:32,0x9dc:48,0x9e0:64,
        0xa14:2,0xa18:4,0xa1c:6,0xa20:8,0xa0c:320,0xa10:16,0xa00:0x3f1eb851,0xa04:1,0xa08:1,0xa24:9,0xa28:11}
    for off,v in values.items():m.store(OBJ+off,4,v)
    for n,off in enumerate((0x950,0x960,0x980,0x990,0x9a0,0x9c0)):m.write(OBJ+off,bytes((n*32+i)&255 for i in range(16)))
    def api(a):
        if a in(0x166958,0x154368):
            assert m.r[4]==0 and m.r[5]==OBJ+0x58
            props=[[k,m.bytes(v,16).hex()if k in(0x39,0x12,0xc8)else v]for k,v in m.props(m.r[6],m.r[7])]
            m.events.append(('create',a,props));m.r[2]=PANE if a==0x166958 else LABEL
        elif a==0x14b6c8:m.events.append(('primitive',m.r[4]))
        elif a==0x14c778:m.events.append(('draw',m.r[4]))
        else:raise AssertionError(('unmodelled service',hex(a)))
    m.api=api;_,n=m.invoke(0x161dbc,OBJ);steps+=n
    primary=0x950 if pressed else 0x990;secondary=0x960 if pressed else 0x9a0;font=0x980 if pressed else 0x9c0
    pane=[(9,2880),(11,160),(0x15,0),(0x3a,3),(14,4480),(16,416),(0x1a,1),(0x49,7),(0x48,22),
        (0x43,1),(0x44,0),(0x45,1),(0x46,0),(0x3c,16),(0x3e,32),(0x40,48),(0x42,64),(0x4a,2),(0x4b,4),(0x4c,6),(0x4d,8),
        (0x39,m.bytes(OBJ+secondary,16).hex()),(0x12,m.bytes(OBJ+primary,16).hex())]
    label=[(0xc6,text or OBJ+0x58),(0xd6,0x2500000),(9,0),(11,0),(14,0),(16,0),(0x29,0),(0x13,0),(0xd4,1),(0x3c,16),(0x3e,32),
        (0xca,320),(0xcc,16),(0x40,0),(0x42,0),(0xc7,0x3f1eb851),(0xcd,1),(0xce,1),(0xd0,9),(0xd2,11),(0xc8,m.bytes(OBJ+font,16).hex())]
    assert m.events==[('create',0x166958,[list(x)for x in pane]),('create',0x154368,[list(x)for x in label])],m.events;checks+=88
    assert[m.load(OBJ+o,4)for o in(0x4d0,0x910,0x914,0x920,0x9f8,0x9fc)]==[2,PANE,LABEL,0,0,0];checks+=6
    _,n=m.invoke(0x1621bc,OBJ);steps+=n
    assert m.events[-3:]==[('primitive',OBJ),('draw',PANE),('draw',LABEL)];checks+=3
    rows.append(dict(pressed=pressed,text=text,events=m.events))
report=dict(status='passed',cases=len(rows),compared_fields=checks,original_instructions=steps,rows=rows,
    scope='Original final button initializer and settled button draw with owned pane/label factory boundaries; actual transition descriptor initialization executes. Child allocation, active color interpolation, inherited update propagation and child rasterization remain separate.')
(HERE/'button_children_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','cases','compared_fields','original_instructions')}))
