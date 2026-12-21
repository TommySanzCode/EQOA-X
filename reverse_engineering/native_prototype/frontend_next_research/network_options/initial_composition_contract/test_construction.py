"""Run original wrapper words; compare every ordered factory property.

Object allocation/registration is a recorded service boundary, not reimplemented
widget initialization. Color pointer contents are captured before stack reuse.
"""
from pathlib import Path
from fractions import Fraction
import json,struct
from original_runner import Machine
from source_tools import get
HERE=Path(__file__).resolve().parent
PARENT=0x2100000;RECT=0x2200000;TEXT=0x2300000
COLOR_KEYS={0x12,0x16,0x5c,0x5d,0x60,0x61,0x62,0x65}
RANGES=((0x10f140,0x10ff00),(0x1102f8,0x1104d0),(0x137f28,0x138138),
        (0x170638,0x1706ac),(0x170d48,0x171700),(0x179748,0x179900),(0x1a00b0,0x1a01c0))
def signed64(n):return n&0xffffffffffffffff
def machine(rect):
    m=Machine(include=RANGES);m.write(RECT,struct.pack('<4i',*rect));m.write(TEXT,b'Original label\0')
    m.store(0x1b8d2c,4,PARENT);m.zero(0x1b6b60,0x220)
    # Source theme's default banks, supplied here independently of test_theme.
    for src,dst,n in((0x4f8820,0x1b6b60,32),(0x4f8870,0x1b6bc0,16),(0x4f8980,0x1b6d10,64)):
        m.write(dst,get(m.data,src,n))
    focus=bytearray(get(m.data,0x4f8860,16));focus[3::4]=bytes([128]*4);m.write(0x1b6bb0,focus)
    m.store(0x1b6d70,4,0x3f2e147a);m.store(0x1b6d74,4,0x3f1930bd)
    def api(a):
        if a in(0x161d24,0x166958,0x1513b4):
            ident=0x2400000+0x1000*sum(e['kind']=='create' for e in m.events)
            props=m.props(m.r[6],m.r[7]);resolved=[]
            for key,value in props:
                resolved.append([key,m.bytes(value,16).hex()if key in COLOR_KEYS else value])
            m.events.append(dict(kind='create',factory=a,parent=m.r[4],name=m.r[5],id=ident,properties=resolved))
            m.r[2]=ident
        elif a==0x14b1a8:m.events.append(dict(kind='tail',id=m.r[4]))
        elif a==0x14cfb8:m.events.append(dict(kind='open',id=m.r[4]))
        else:raise AssertionError(('unmodelled service',hex(a)))
    m.api=api;return m
def rect_props(rect):return [(8,signed64(rect[0])),(10,signed64(rect[1])),(13,signed64(rect[2])),(15,signed64(rect[3]))]
def pane_props(rect,color,first):
    p=rect_props(rect)+[(0x14,0),(0x1a,1),(0x12,color),(0x47,0)]+[(k,0)for k in(0x43,0x44,0x45,0x46,0x3b,0x3d,0x3f,0x41)]
    if first:p.append((0x11,0))
    return [list(x)for x in p]
def decorations(m,rect):
    x,y,w,h=rect;factor=Fraction.from_float(struct.unpack('<d',get(m.data,0x4f8ea8,8))[0]);k=int(h*factor)
    shapes=((x,y,w,k),(x,y+k,w,h-k),(x,y,w,2),(x,y+h-2,w,2))
    return [pane_props(r,m.bytes(0x1b6d10+16*i,16).hex(),i<2)for i,r in enumerate(shapes)]
def button_props(m,rect,style,align,pad,text,scale):
    p=rect_props(rect)+[(0xd4,1),(0xcd,align),(0xce,1)]+[(k,0)for k in(0x43,0x44,0x45,0x46,0x14,0x63,0x5e,0x47,0x3b,0x3d,0x3f,0x41)]
    p += [(0x1a,1),(0x11,style),(0x13,0),(0xd6,0x4f8e00),(0x61,bytes(16).hex()),(0x65,m.bytes(0x1b6bc0,16).hex())]
    if style==1:p += [(0x5c,m.bytes(0x1b6bb0,16).hex()),(0x60,m.bytes(0x1b6bc0,16).hex())]
    if text:p += [(0x66,text),(0xc7,scale),(0xc9,signed64(pad))]
    return [list(x)for x in p]
rows=[];steps=checks=0
def check(m,name,address,args,expected):
    global steps,checks
    _,n=m.invoke(address,*args);creates=[e for e in m.events if e['kind']=='create']
    assert [e['properties']for e in creates]==expected,(name,creates,expected)
    for i,e in enumerate(creates):
        assert m.events[2*i]==e and m.events[2*i+1]==dict(kind='tail',id=e['id'])
        assert e['parent']==PARENT
    checks+=sum(len(e)*2 for e in expected)+len(creates)*3;steps+=n
    rows.append(dict(name=name,address=address,instructions=n,events=m.events));return creates

# Both real wrapper rectangles, signed positions, and split boundaries.
for rect in((180,10,280,26),(0,0,320,28),(-5,-9,1,2),(0,0,640,40),(4,7,19,5),(0,0,8,10)):
    m=machine(rect);check(m,'decorations_'+str(rect),0x10f998,(PARENT,RECT),decorations(m,rect))
for style in(0,1,2):
    for text in(0,TEXT):
        for decorate in(0,1):
            rect=(16,6,320,28);m=machine(rect);scale=0x3f2e147a;m.f[12]=scale;m.store(0x80000,8,0x1b6bb0)
            expected=[button_props(m,rect,style,0,20,text,scale)]
            if decorate:expected+=decorations(m,rect)
            check(m,f'button_style{style}_text{bool(text)}_decoration{decorate}',0x10f140,
                  (PARENT,RECT,decorate,style,0,20,text,0x4f8e60),expected)
rect=(180,10,280,26);m=machine(rect)
check(m,'actual_title_wrapper',0x10f808,(PARENT,TEXT),[button_props(m,rect,0,1,0,TEXT,m.load(0x1b6d74,4))]+decorations(m,rect))
rect=(0,0,320,28);m=machine(rect)
check(m,'actual_row_label_wrapper',0x10f878,(PARENT,RECT,TEXT),[button_props(m,rect,1,0,20,TEXT,m.load(0x1b6d70,4))]+decorations(m,rect))
for rect in((0,75,640,298),(144,64,352,40),(144,108,352,40),(144,152,352,40),(144,196,352,40),(16,6,320,28)):
    m=machine(rect);expected=rect_props(rect)+[(0x14,0),(0x12,bytes(16).hex()),(0x16,bytes(16).hex()),(0x1a,1)]
    check(m,'shell_'+str(rect),0x1102f8,(PARENT,RECT),[[list(x)for x in expected]])
m=machine((0,0,2,2))
p=rect_props((0,0,2,2))+[(0x14,0),(0x3b,8),(0x3d,8),(0x3f,8),(0x41,8),(0x11,0),(0x63,22),(0x5e,22),(0xd4,1),(0xcd,0),(0xce,1),
    (0x62,m.bytes(0x1b6b60,16).hex()),(0x5d,m.bytes(0x1b6b60,16).hex()),(0xc7,0),(0x66,0x4fc820),(0x13,0),
    (0x43,1),(0x45,1),(0x44,1),(0x46,1),(0x61,m.bytes(0x1b6b70,16).hex()),(0x5c,m.bytes(0x1b6b70,16).hex())]
created=check(m,'actual_pointer_constructor',0x137f28,(),[[list(x)for x in p]])
assert m.load(0x10c76f0,4)==created[0]['id'];checks+=1
report=dict(status='passed',cases=len(rows),compared_fields=checks,original_instructions=steps,rows=rows,
    scope='Every ordered property and factory/tail operation from original source wrappers; allocation is a recorded boundary. No pane raster, text measurement, animation, or rendered-screen equivalence claim.')
(HERE/'construction_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','cases','compared_fields','original_instructions')}))
