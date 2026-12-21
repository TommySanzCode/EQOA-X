"""Original fourteen center color writes versus independent fixed integer model."""
from pathlib import Path
import itertools,json,random
from original_runner import Machine
from center_model import local_points,vertex_color
from source_tools import get
HERE=Path(__file__).resolve().parent
OBJ=0x2100000;m=Machine((0x167ecc,0x16831c),(0x169bb8,0x169d18),(0x14b844,0x14b940),(0x14bd78,0x14bfa4))
color_sets=[get(m.data,0x4f8980+16*i,16)for i in range(4)]+[get(m.data,0x4f8820,16)]
cases=[]
for bank,ci,opacity,shape in itertools.product((0,1),range(5),(0,1,128,254,255),((4480,416,0,0),(5120,32,0,0),(32,32,128,352),(0,0,0,64))):
    w,h,margin,style=shape;cases.append(dict(bank=bank,width=w,height=h,margins=[margin]*4,style=style,flags=[1]*4 if margin else [0]*4,rgba=color_sets[ci].hex(),opacity=opacity))
rows=[];steps=checks=0
for index,c in enumerate(cases):
    m.zero(OBJ,0x6000);m.write(OBJ+0x5c0,bytes.fromhex(c['rgba']))
    fields={0x4ec:c['bank'],0x5ac:c['width'],0x5b0:c['height'],0x5ed0:c['style'],0x618:c['opacity']}
    fields.update({0x5eb0+4*i:v for i,v in enumerate(c['margins'])});fields.update({0x5ed4+4*i:v for i,v in enumerate(c['flags'])})
    for off,v in fields.items():m.store(OBJ+off,4,v)
    _,count=m.invoke(0x167ecc,OBJ);steps+=count
    actual=[m.bytes(OBJ+0x980+c['bank']*0x8c0+i*32,4)for i in range(14)]
    expected=[vertex_color(bytes.fromhex(c['rgba']),c['width'],c['height'],x,y,c['opacity'])for x,y in local_points(c['width'],c['height'],c['margins'],c['style'],c['flags'])]
    assert actual==expected,(index,c,[v.hex()for v in actual],[v.hex()for v in expected]);checks+=56
    rows.append(dict(input=c,colors=[list(v)for v in actual],instructions=count))
report=dict(status='passed',cases=len(rows),compared_bytes=checks,original_instructions=steps,rows=rows,
    scope='Original center color caller, reduction helper, and original two-stage interpolation execute, compared to independent center point/color model. No border colors or raster execution.')
(HERE/'center_color_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','cases','compared_bytes','original_instructions')}))
