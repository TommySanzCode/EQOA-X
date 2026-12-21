"""Compare all 310 source vertices in both banks against the bounded model."""
from pathlib import Path
import itertools,json
from original_runner import Machine
from geometry_model import records
HERE=Path(__file__).resolve().parent;OBJ=0x2100000
m=Machine();samples=json.loads((HERE/'sample_verification.json').read_text())['rows']
for row in samples:m.store(0x10cd6d0+row['index']*4,4,int(row['word'],16))
rows=[];checks=steps=0
sizes=((0,0),(1,1),(32,32),(64,128),(511,511),(512,512),(513,513),(5120,448),(5632,640),(10240,7168),(32767,32767))
positions=((0,0,0,0x6c00,0x7200),(2304,1024,0,0x6c00,0x7200),(-65535,65535,-65535,0,65535),(65535,-65535,65535,65535,0))
for bank,(width,height),(x,y,bias,ox,oy)in itertools.product((0,1),sizes,positions):
    m.zero(OBJ,0x6000)
    for off,value in((0x4ec,bank),(0x5ac,width),(0x5b0,height),(0x5a0,x),(0x5a4,y),(0x5d4,bias),(0x4dc,ox),(0x4e0,oy),(0x5ed0,352)):
        m.store(OBJ+off,4,value)
    for off in(0x5eb0,0x5eb4,0x5eb8,0x5ebc):m.store(OBJ+off,4,128)
    for off in(0x5ec0,0x5ec4,0x5ec8,0x5ecc,0x5ed4,0x5ed8,0x5edc,0x5ee0):m.store(OBJ+off,4,1)
    _,count=m.invoke(0x169950,OBJ);steps+=count
    expected=records(width,height,x,y,bias,ox,oy,bank)
    for group in expected:
        actual=[(m.load(OBJ+group['offset']+i*32,2),m.load(OBJ+group['offset']+i*32+2,2))for i in range(len(group['xy']))]
        assert actual==group['xy'],(bank,width,height,x,y,hex(group['offset']),actual,group['xy'])
        checks+=2*len(actual)
    rows.append(dict(bank=bank,width=width,height=height,x=x,y=y,bias=bias,origin_x=ox,origin_y=oy,groups=expected,instructions=count))
report=dict(status='passed',cases=len(rows),compared_halfwords=checks,original_instructions=steps,groups_per_case=21,vertices_per_case=310,rows=rows,
    scope='Original169950 and all called shape1 geometry writers. Actual sampled table words supplied from original initializer-loop proof. No colors, enabled packet scheduling, raster coverage or target execution claim.')
(HERE/'geometry_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('status','cases','compared_halfwords','original_instructions')}))
