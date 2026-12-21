"""Every pointer RGBA byte versus original color-writer instructions."""
from pathlib import Path
import itertools,json,random
from original_runner import Machine
from geometry_model import records,center
HERE=Path(__file__).resolve().parent;OBJ=0x2100000
m=Machine()
for row in json.loads((HERE/'sample_verification.json').read_text())['rows']:
    m.store(0x10cd6d0+row['index']*4,4,int(row['word'],16))
randomizer=random.Random(0x167e6c)
# Frozen theme proof107b38 selects these defaults and copies them into the
# runtime banks1b6b70/1b6b60. Those runtime banks are zero in the ELF itself.
palettes=[(m.bytes(0x4f8830,16),m.bytes(0x4f8820,16)),(bytes(16),bytes(16))]
palettes +=[(bytes(randomizer.randrange(256)for _ in range(16)),bytes(randomizer.randrange(256)for _ in range(16)))for _ in range(2)]
rows=[];steps=checks=0
for bank,(w,h),opacity,(primary,border)in itertools.product((0,1),((0,0),(1,1),(32,32),(511,513),(5120,448),(5632,640),(32767,32767)),(0,1,128,255),palettes):
    m.zero(OBJ,0x6000);m.write(OBJ+0x5c0,primary);m.write(OBJ+0x5ea0,border)
    fields={0x4ec:bank,0x5ac:w,0x5b0:h,0x618:opacity,0x5ed0:352,0x5e90:0}
    fields.update({off:128 for off in(0x5eb0,0x5eb4,0x5eb8,0x5ebc)})
    fields.update({off:1 for off in(0x5ec0,0x5ec4,0x5ec8,0x5ecc,0x5ed4,0x5ed8,0x5edc,0x5ee0)})
    for off,v in fields.items():m.store(OBJ+off,4,v)
    _,count=m.invoke(0x167e6c,OBJ);steps+=count;groups=records(w,h,origin_x=0,origin_y=0,bank=bank);colors=[]
    for gi,g in enumerate(groups):
        expected=[]
        for vi,(x,y)in enumerate(g['xy']):
            if gi<5:color=center.vertex_color(primary,w,h,x,y,opacity)
            else:
                index=(gi-5)%3+vi%2 if gi<17 else vi//2
                raw=border[index*4:index*4+4];color=bytes((*raw[:3],raw[3]*opacity//255))
            expected.append(color)
        actual=[m.bytes(OBJ+g['offset']-16+vi*32,4)for vi in range(len(g['xy']))]
        assert actual==expected,(bank,w,h,opacity,gi,[v.hex()for v in actual],[v.hex()for v in expected]);checks+=4*len(actual)
        colors.append([list(v)for v in actual])
    rows.append(dict(bank=bank,width=w,height=h,opacity=opacity,primary=primary.hex(),border=border.hex(),colors=colors,instructions=count))
report=dict(status='passed',cases=len(rows),compared_bytes=checks,original_instructions=steps,rows=rows,
    scope='Actual167e6c primary/inner/flat-border/edge path, exact source table samples, all310RGBA words. First palette is original initial-pointer data; others expose interpolation/opacity ordering. Pixel coverage, GS rounding and inherited opacity remain separate.')
(HERE/'color_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','cases','compared_bytes','original_instructions')}))
