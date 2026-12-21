"""Execute every geometric writer for original zero-border decorative panes."""
from pathlib import Path
import itertools,json
from original_runner import Machine
HERE=Path(__file__).resolve().parent
OBJ=0x2100000
m=Machine((0x169950,0x16ce00))
rows=[];checks=steps=0;written=set();normal_store=m.store
def store(a,n,v):
    if OBJ<=a<OBJ+0x6000:
        assert n in(2,8),(hex(m.pc),hex(a),n)
        # Source A+D vertex records are RGBAQ at0(mod32), XYZ2 at16(mod32).
        # Border writers also copy the RGBAQ/tag words; those are not vertices.
        if a%32==16:written.add(a)
    normal_store(a,n,v)
rows=[]
for bank,width,height,x,y in itertools.product((0,1),(280*16,320*16),(32,11*16,12*16,15*16,16*16),(0,180*16),(0,10*16)):
    m.store=normal_store;m.zero(OBJ,0x6000)
    for off,value in((0x4ec,bank),(0x5a0,x),(0x5a4,y),(0x5ac,width),(0x5b0,height),(0x4dc,0x6c00),(0x4e0,0x7200)):
        m.store(OBJ+off,4,value)
    # Actual gPane corner shape and dimensions supplied by10f998: allzero.
    for off in(0x5ed4,0x5ed8,0x5edc,0x5ee0,0x5ee4,0x5ee8,0x5eec,0x5ef0,0x5ef4,0x5ef8):m.store(OBJ+off,4,1)
    written.clear();m.store=store;_,count=m.invoke(0x169950,OBJ);steps+=count
    groups=[]
    for a in sorted(written):
        assert a%16==0,(hex(a),hex(m.pc))
        if not groups or a!=groups[-1][-1]+32:groups.append([])
        groups[-1].append(a)
    center=OBJ+bank*0x8c0+0x990;assert sum(g[0]==center for g in groups)==1
    group_rows=[]
    for g in groups:
        xy=[(m.load(a,2),m.load(a+2,2))for a in g]
        p=xy[0];q=next((q for q in xy if q!=p),p)
        areas=[(q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])for r in xy]
        if g[0]!=center:assert all(v==0 for v in areas),(bank,width,height,hex(g[0]-OBJ),xy,areas)
        else:assert len(xy)==14 and any(areas)
        checks+=len(areas);group_rows.append(dict(offset=g[0]-OBJ,vertices=len(xy),collinear=all(v==0 for v in areas),xy=xy))
    rows.append(dict(bank=bank,width=width,height=height,x=x,y=y,groups=group_rows,instructions=count))
m.store=normal_store
report=dict(status='passed',cases=len(rows),compared_areas=checks,original_instructions=steps,rows=rows,
    scope='All original169950 geometric writers execute for actual positive-size zero-margin, zero-style, corner-shape0 decoration inputs. All written auxiliary groups are collinear, while the14-point center is nondegenerate. Original output packed coordinates use initial origin without wrap; no GPU rasterization or full widget/pixel equivalence.')
(HERE/'zero_border_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','cases','compared_areas','original_instructions')}))
