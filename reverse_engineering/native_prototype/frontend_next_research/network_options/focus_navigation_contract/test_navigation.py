"""Compare a declarative navigation model with pinned original instructions.

Widget property callbacks are the only substituted services. The original
eligibility, registration traversal, math wrapper/core +1 path and branch
decisions execute. COP1 arithmetic has the explicitly bounded binary32 model
described in CONTRACT.md; this is not a PS2 execution claim.
"""
from pathlib import Path
import dataclasses, hashlib, json, random, sys
sys.dont_write_bytecode=True
from navigation_model import Entry, Widget, select, bits
from original import execute, Machine
from source_pin import program, sha

HERE=Path(__file__).resolve().parent
H=[0x2000000+4096*i for i in range(32)]
UNWRITTEN=(0x13572468,0x24681357)
data,words=program()
cases=[]; steps=0; checks=0; visited=set(); families={}
frozen={p:sha(p.read_bytes()) for sub in ('initial_input_contract','initial_screen')
        for p in (HERE.parent/sub).rglob('*') if p.is_file() and
        not any(s in p.parts for s in ('ghidra_project','cache','settings','__pycache__'))}

def check(name, entries, widgets, current=0, x=0, y=0, direction=3,
          guard=True, secondary=(), expected='model'):
    global steps,checks
    expected_point,trace,ratios,route=select(entries,secondary,widgets,current,x,y,direction,guard)
    if expected!='model':assert expected_point==expected,(name,'hand expectation',expected_point,expected)
    actual,out,actual_trace,actual_ratios,count,pcs=execute(data,words,entries,secondary,widgets,current,x,y,direction,guard)
    assert actual==int(expected_point is not None),(name,'return',actual,expected_point)
    assert out==(UNWRITTEN if expected_point is None else expected_point),(name,'point',out,expected_point)
    assert actual_trace==trace,(name,'property order',actual_trace,trace)
    assert actual_ratios==ratios,(name,'powf arguments',actual_ratios,ratios)
    steps+=count;checks+=3+2*len(trace)+len(ratios);visited.update(pcs)
    family=name.split('/')[0];families[family]=families.get(family,0)+1
    cases.append(dict(name=name,entries=[dataclasses.asdict(e)for e in entries],
        secondary=[dataclasses.asdict(e)for e in secondary],
        widgets={hex(h):dataclasses.asdict(w)for h,w in widgets.items()},
        current=current,query=[x,y,direction,int(guard)],result=actual,out=out,
        property_trace=actual_trace,powf_argument_words=actual_ratios,
        model_route=route,instructions=count))

# Actual settled initial four-row dimensions. Each direction/endpoint has an
# independently stated expectation, rather than only a second implementation.
rows={H[i]:Widget(144,139+44*i,352,40)for i in range(4)}
entries=[Entry(h)for h in rows]
for i in range(4):
    for d in range(5):
        target=(320,159+44*(i-1))if d==2 and i>0 else(
               (320,159+44*(i+1))if d==3 and i<3 else(
               (320,159+44*i)if d==4 else None))
        check(f'initial_rows/{i}/{d}',entries,rows,H[i],320,159+44*i,d,expected=target)
for mask in range(16):
    w={h:dataclasses.replace(v,opacity=255 if mask&(1<<i)else 0)for i,(h,v)in enumerate(rows.items())}
    for guard in (False,True):
        for i in range(4):
            for d in range(5):check(f'row_opacity/{mask}/{guard}/{i}/{d}',entries,w,H[i],320,159+44*i,d,guard)

# Source gate and strict opacity equality, including irrelevant flag bits.
for flags in (0,1,2,3,0x80000000,0xffffffff):
    for gate in (0,1,-1,0x80000000):
        for opacity in (0,1,254,255,256,-1):
            for guard in (False,True):
                e=[Entry(H[0],flags=flags,gate=gate)]
                want=(0,44)if(not(flags&1)or gate!=0)and(not guard or opacity==255)else None
                check(f'eligibility/{flags}/{gate}/{opacity}/{guard}',e,{H[0]:Widget(0,44,opacity=opacity)},guard=guard,expected=want)

for d in range(4):
    for forward in (9,10,11,100):
        for across in (0,forward*4,forward*4+1,-forward*4,-forward*4-1):
            p=[0,0];axis=0 if d<2 else 1;p[axis]=forward*(-1 if d in (0,2)else 1);p[1-axis]=across
            want=tuple(p)if forward>10 and abs(across)<=4*forward else None
            check(f'direction_cutoff/{d}/{forward}/{across}',[Entry(H[0])],{H[0]:Widget(*p)},direction=d,expected=want)

# Hand-checked tie order, nearest mode, large score, and current-widget inclusion.
for reverse in (False,True):
    e=[Entry(H[0]),Entry(H[1])];w={H[0]:Widget(-20,40),H[1]:Widget(20,40)}
    if reverse:e.reverse()
    for d in (3,4):check(f'tie/{reverse}/{d}',e,w,direction=d,expected=w[e[0].widget].center())
check('first_above_initial_best/directional',[Entry(H[0])],{H[0]:Widget(0,50000000)},expected=(0,50000000))
check('first_above_initial_best/nearest',[Entry(H[0])],{H[0]:Widget(20000,20000)},direction=4,expected=(20000,20000))
check('current_inclusion/directional',[Entry(H[0])],{H[0]:Widget(0,44)},current=H[0],expected=(0,44))
check('current_inclusion/nearest',[Entry(H[0])],{H[0]:Widget(0,0)},current=H[0],direction=4,expected=(0,0))

for d,key in enumerate(('left','right','up','down')):
    # An explicit link overrides direction, slope, registration and target gate.
    for registered in (False,True):
        w={H[0]:Widget(0,0),H[1]:Widget(7,-7)}
        e=[Entry(H[0],**{key:H[1]})]+([Entry(H[1],flags=1)]if registered else [])
        check(f'explicit_neighbor/{d}/{registered}',e,w,H[0],direction=d,expected=(7,-7))
    for current_bad in (False,True):
        for target_opacity in (254,255):
            for guard in (False,True):
                # Geometric fallback is below the cursor only; all directions
                # still compared including failed explicit link processing.
                w={H[0]:Widget(0,0),H[1]:Widget(7,-7,opacity=target_opacity),H[2]:Widget(0,44)}
                e=[Entry(H[0],flags=int(current_bad),**{key:H[1]}),Entry(H[2])]
                check(f'explicit_gate/{d}/{current_bad}/{target_opacity}/{guard}',e,w,H[0],direction=d,guard=guard)
    # The first current-widget match with no link stops the explicit scan.
    e=[Entry(H[0]),Entry(H[0],**{key:H[1]})]
    check(f'duplicate_current/{d}',e,{H[0]:Widget(0,0),H[1]:Widget(100,100)},H[0],direction=d,expected=None)

primary=[Entry(H[0])];secondary=[Entry(H[1])];w={H[0]:Widget(0,20),H[1]:Widget(0,80)}
check('bank_priority/nonempty',primary,w,secondary=secondary,expected=(0,80))
check('bank_priority/empty',primary,w,secondary=[],expected=(0,20))
check('bank_priority/ineligible_secondary_no_primary',primary,w,secondary=[Entry(H[1],flags=1)],expected=None)
for d in (-1,0,1,2,3,4,5,0x7fffffff):check(f'empty/{d}',[],{},direction=d,expected=None)
for d in (-1,5,0x7fffffff):check(f'invalid_direction/{d}',entries,rows,current=H[0],direction=d,expected=None)

for width in (-31,-3,-1,0,1,3,31):
    for height in (-31,-3,-1,0,1,3,31):
        widget=Widget(-20,50,width,height)
        check(f'signed_centers/{width}/{height}',[Entry(H[0])],{H[0]:widget},direction=4,expected=widget.center())

# Original ADDU/SUBU/SRA are 32-bit operations. These owned-value fixtures
# exercise wrap without introducing a zero denominator or invalid pointer.
for d in range(4):
    axis=0 if d<2 else 1
    query=[0,0];query[axis]=-2147483643 if d in (0,2)else 2147483642
    check(f'signed_wrap/threshold/{d}',[Entry(H[0])],{H[0]:Widget(0,0)},
          x=query[0],y=query[1],direction=d,expected=(0,0))
for x,y,width,height in ((2147483647,0,3,0),(0,-2147483648,0,-3),(-2147483648,2147483647,-3,3)):
    widget=Widget(x,y,width,height)
    check(f'signed_wrap/center/{x}/{y}',[Entry(H[0])],{H[0]:widget},direction=4,expected=widget.center())

# Reproducible varied registrations. No zero forward division, NaNs, infs,
# denormals, invalid pointers or stateful property getters are admitted.
rng=random.Random(0x106c98)
for n in range(1500):
    total=rng.randrange(1,17)
    w={H[i]:Widget(rng.randint(-2048,2048),rng.randint(-2048,2048),rng.randrange(0,257),rng.randrange(0,257),rng.choice((0,127,254,255,255,255)))for i in range(total)}
    e=[]
    for h in w:
        links=[rng.choice([0]*12+list(w))for _ in range(4)]
        e.append(Entry(h,rng.randrange(4),*links,rng.choice((0,0,0,1,-1))))
    rng.shuffle(e)
    current=rng.choice([0]+list(w));d=rng.randrange(7)-1
    other=[]
    if n%7==0:other=e[:len(e)//2];e=e[len(e)//2:]
    check(f'random/{n}',e,w,current,rng.randint(-2048,2048),rng.randint(-2048,2048),d,bool(n&1),other)

# Execute the actual powf wrapper and core's exponent +1 shortcut. These do not
# substitute a host powf/atan call; finite source arguments return unchanged.
pow_cases=[]
for word in (0,0x80000000,0x3e800000,0x3f000000,0x3f800000,0x40400000,
             0x40800000,0x40800001,0x41a00000,0x4b800000,0x7f7fffff):
    m=Machine(data,words);m.f[12]=word;m.f[13]=0x3f800000
    _,count=m.invoke(0x19ba68)
    assert m.f[0]==word,('original powf +1',hex(word),hex(m.f[0]))
    assert m.load(0x5014d0,4)==1
    steps+=count;checks+=2;visited.update(m.visited)
    pow_cases.append(dict(input_word=word,result_word=m.f[0],instructions=count))

assert all(p.exists()and sha(p.read_bytes())==digest for p,digest in frozen.items()),'Frozen dependency mutation'
raw=json.dumps(cases,indent=2)+'\n';(HERE/'cases.json').write_text(raw)
report=dict(status='passed',navigation_cases=len(cases),powf_cases=len(pow_cases),
    compared_checks=checks,interpreted_instructions=steps,unique_original_instructions=len(visited),
    families=families,powf=pow_cases,cases_sha256=sha((HERE/'cases.json').read_bytes()),
    source_evidence_sha256=sha((HERE/'source_evidence.json').read_bytes()),
    interpreter_sha256=sha((HERE/'original.py').read_bytes()),
    model_sha256=sha((HERE/'navigation_model.py').read_bytes()),
    test_sha256=sha(Path(__file__).read_bytes()),
    preserved_frozen_files=len(frozen),frozen_pins={str(p.relative_to(HERE.parent)):v for p,v in frozen.items()},
    executed_addresses=[f'{p:08x}'for p in sorted(visited)],
    scope='Original control flow and finite host-binary32 arithmetic with controlled widget property services; settled four-row decisions use exact small integer/zero-slope arithmetic. Not PS2 hardware execution or complete NTGUI input integration.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in ('status','navigation_cases','powf_cases','compared_checks','interpreted_instructions','unique_original_instructions','preserved_frozen_files')}))
