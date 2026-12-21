"""Original per-vertex two-stage color interpolation, including opacity order."""
from pathlib import Path
import itertools,json
from original_runner import Machine
from source_tools import get
HERE=Path(__file__).resolve().parent
COLORS=0x2100000;OUT=0x2200000
m=Machine(include=((0x14b844,0x14b940),(0x14bd78,0x14bfa4)))
def div0(n,d):return abs(n)//abs(d)*(-1 if(n<0)!=(d<0)else 1)
def interpolate(a,b,x,width):return [(a[i]+b[i])>>1 if width==0 else div0(b[i]*x+a[i]*(width-x),width)for i in range(4)]
def model(raw,width,height,x,y,opacity):
    colors=[list(raw[i:i+4])for i in range(0,16,4)];top=interpolate(colors[0],colors[1],x,width);bottom=interpolate(colors[2],colors[3],x,width)
    for row in(top,bottom):
        row[:]=[max(0,v)for v in row];row[3]=div0(row[3]*opacity,255);row[:]=[v&255 for v in row]
    return bytes(v&255 for v in interpolate(top,bottom,y,height))
sets=[get(m.data,0x4f8980+16*i,16)for i in range(4)]+[get(m.data,0x4f8820,16),bytes([0,255,12,255,128,64,255,1,255,0,64,129,3,117,93,65])]
rows=[];steps=checks=0
for i,width,height,opacity in itertools.product(range(len(sets)),(0,32,4480),(0,32,448),(0,1,128,254,255)):
    raw=sets[i];m.write(COLORS,raw)
    for x,y in((0,0),(width,height),(width//2,height//2),(width//3,height//3),(-7,-11),(width+5,height+7)):
        m.zero(OUT,4);_,count=m.invoke(0x14bd78,width,height,COLORS,opacity,x,y,OUT);steps+=count
        expected=model(raw,width,height,x,y,opacity);actual=m.bytes(OUT,4)
        assert actual==expected,(i,width,height,opacity,x,y,actual.hex(),expected.hex());checks+=4
        if width==4480 and height==448 and x==width//2 and y==height//2:
            rows.append(dict(color_set=i,opacity=opacity,point=[x,y],rgba=list(actual)))
report=dict(status='passed',cases=checks//4,compared_bytes=checks,original_instructions=steps,center_rows=rows,
    scope='Original integer interpolation and alpha modulation vs independent integer formula, with both zero-size branches and out-of-bounds extrapolation. Alpha modulation occurs between horizontal and vertical interpolation. This computes vertex RGBA only; no GS interpolation/raster coverage equivalence.')
(HERE/'pane_color_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','cases','compared_bytes','original_instructions')}))
