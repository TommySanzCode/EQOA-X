"""Original fourteen center coordinates and bank write isolation."""
from pathlib import Path
import itertools,json,random
from original_runner import Machine
from center_model import packed_points
HERE=Path(__file__).resolve().parent
OBJ=0x2100000;m=Machine((0x169988,0x169d18));rng=random.Random(0x169988)
cases=[]
# Actual decoration/title/row and small pointer-sized outer geometry.
for width,height,margin in((280*16,15*16,0),(280*16,11*16,0),(320*16,16*16,0),(320*16,12*16,0),(320*16,32,0),(32,32,128)):
    for bank in(0,1):
        for flags in itertools.product((0,1),repeat=4):
            cases.append(dict(width=width,height=height,margins=[margin]*4,style=352 if margin else 0,flags=list(flags),x=180*16,y=10*16,bias=0,origin_x=0x6c00,origin_y=0x7200,bank=bank))
for i in range(700):
    cases.append(dict(width=rng.choice([0,1,32,127,416,4480,5120]),height=rng.choice([0,1,32,127,416,448]),margins=[rng.randrange(0,300)for _ in range(4)],style=rng.choice([-9,-1,0,1,63,64,352]),flags=[rng.randrange(2)for _ in range(4)],x=rng.randrange(-40000,40001),y=rng.randrange(-40000,40001),bias=rng.randrange(-16,17),origin_x=rng.randrange(65536),origin_y=rng.randrange(65536),bank=rng.randrange(2)))
rows=[];steps=checks=0
for index,c in enumerate(cases):
    m.zero(OBJ,0x6000)
    fields={0x5ac:c['width'],0x5b0:c['height'],0x5a0:c['x'],0x5a4:c['y'],0x5d4:c['bias'],0x4dc:c['origin_x'],0x4e0:c['origin_y'],0x4ec:c['bank'],0x5ed0:c['style']}
    fields.update({0x5eb0+4*i:v for i,v in enumerate(c['margins'])});fields.update({0x5ed4+4*i:v for i,v in enumerate(c['flags'])})
    for off,value in fields.items():m.store(OBJ+off,4,value)
    before=m.bytes(OBJ,0x6000);_,count=m.invoke(0x169988,OBJ);steps+=count
    base=OBJ+c['bank']*0x8c0+0x990;actual=[(m.load(base+i*32,2),m.load(base+i*32+2,2))for i in range(14)]
    expected=packed_points(**{k:v for k,v in c.items()if k!='bank'})
    assert actual==expected,(index,c,actual,expected);checks+=28
    after=m.bytes(OBJ,0x6000);mutable={base-OBJ+i*32+j for i in range(14)for j in range(4)}
    assert all(a==b for i,(a,b)in enumerate(zip(before,after))if i not in mutable);checks+=1
    rows.append(dict(input=c,xy=actual,instructions=count))
report=dict(status='passed',cases=len(rows),compared_values=checks,original_instructions=steps,rows=rows,
    scope='Original169988→169bb8 vs independent integer14-vertex model; both banks, real wrapper sizes, signed quarter-width division, margin shrinking and16-bit packed coordinates. No border mesh, vertex colors, display context, active flags or GS rasterization claim.')
(HERE/'center_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','cases','compared_values','original_instructions')}))
