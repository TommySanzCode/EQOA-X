"""Original label positioning with explicit, supplied font measurement bounds."""
from pathlib import Path
import itertools,json,struct
from original_runner import Machine
from navigation_model import f32
HERE=Path(__file__).resolve().parent
OBJ=0x2100000;TEXT=0x2200000
rows=[];checks=steps=0
for mode,ha,va,bbox in itertools.product((0,1,2),(-1,0,1,2,3),(0,1,3,4,5),((-32.,240.,-16.,1800.),(-31.,239.,3.,1604.))):
    m=Machine(include=((0x154988,0x154d88),));m.zero(OBJ,0x9e0);m.write(TEXT,b'Measured label\0')
    values={0x924:TEXT,0x5a0:2880,0x5a4:160,0x5ac:4480,0x5b0:416,0x5d4:0,0x8d4:0,
        0x98c:16,0x990:32,0x994:48,0x998:64,0x99c:320,0x9a0:16,0x9a4:ha,0x9a8:va,0x9b4:mode,
        0x9b8:0x3f2e147a,0x9d0:0,0x918:123,0x91c:456}
    for off,v in values.items():m.store(OBJ+off,4,v)
    def api(a):
        if a==0x152a00:
            assert m.r[5]==TEXT and m.f[12]==values[0x9b8]
            m.write(m.r[6],struct.pack('<4f',*bbox));m.events.append(('measure',TEXT))
        elif a==0x14b6c8:m.events.append(('size',m.r[5],m.r[6]))
        else:raise AssertionError(('unmodelled service',hex(a)))
    m.api=api;_,count=m.invoke(0x154988,OBJ);steps+=count
    height=int(f32(bbox[1]-bbox[0]));width=int(f32(bbox[3]-bbox[2]));x,y=123,456
    if mode==0:
        x=2880+320+16-int(bbox[2]);y=160+16+48+int(bbox[0])
        assert m.events==[('measure',TEXT),('size',width+640+32+16,height+32+64+48)]
    else:
        assert m.events==[('measure',TEXT)]
        if mode==1:
            x=2880+((4480-width)>>1)if ha==1 else 2880+4480-320-32-width if ha==2 else 2880+16+320
            x-=int(bbox[2]);y=160+16 if va==3 else 160+416-16-height if va==4 else 160+((416-height)>>1)
            y+=int(bbox[0])
    actual=[m.load(OBJ+off,4)for off in(0x910,0x914,0x918,0x91c,0x97c,0x92c)]
    expected=[v&0xffffffff for v in(width,height,x,y,0,0x7fffffff)];assert actual==expected,(mode,ha,va,bbox,actual,expected);checks+=6
    rows.append(dict(mode=mode,horizontal=ha,vertical=va,bbox=bbox,outputs=actual,instructions=count))
report=dict(status='passed',cases=len(rows),compared_words=checks,original_instructions=steps,rows=rows,
    scope='Exact original label alignment branches against independent integer layout with controlled integral measurement bounds; integral CVT.W.S inputs avoid assuming FCR31 rounding. Full font bbox calculation, truncation branches, inherited state and pixel scan conversion are outside these comparisons.')
(HERE/'alignment_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','cases','compared_words','original_instructions')}))
