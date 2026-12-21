from pathlib import Path
import hashlib,json,os,random,struct,subprocess
import reader_oracle as oracle
HERE=Path(__file__).resolve().parent;program=oracle.program();rng=random.Random(0x11180cb0);cases=[]
def add(identity=False,size=64,opened=10,end=None,start=0,read_error=0,fail_at=1,allocation=1,id_return=1,id_status=0,short=0xffffffff):
    h=[int(identity),opened&0xffffffff,(size if end is None else end)&0xffffffff,start&0xffffffff,read_error&0xffffffff,fail_at,allocation,id_return&0xffffffff,id_status,short,0xc001d00d,0]
    cases.append((h,rng.randbytes(8),rng.randbytes(size)+rng.randbytes(1024-size)))
for identity in (False,True):
    for size in (0,1,2,3,47,48,49,127,128,255):add(identity,size)
    for error in (-1,-5,-18,-2147483648):
        add(identity,opened=error);add(identity,end=error);add(identity,start=error);add(identity,read_error=error)
        if identity:add(identity,read_error=error,fail_at=9)
    add(identity,allocation=0);add(identity,opened=0)
for ret in (0,2,-1):add(True,id_return=ret)
for status in (1,0xffffffff):add(True,id_status=status)
for size in (0,1,16,127):
    for count in (0,1,3):add(False,size,short=count)
for _ in range(450):
    identity=bool(rng.randrange(2));size=rng.randrange(0,256)
    add(identity,size,opened=rng.choice([0,10,0xfffffffe]),read_error=rng.choice([0,-1,-5]),fail_at=rng.randrange(1,16),allocation=rng.choice([0,1,1,1]),short=0xffffffff if identity else rng.choice([0xffffffff,0,1,7]))
inputs=bytearray();expected=bytearray();offsets=[];steps=0;visited=set()
for i,(h,id,data) in enumerate(cases):
    inputs+=struct.pack('<12I',*h)+id+data;offsets.append(len(expected))
    try:result,m=oracle.execute(h,id,data[:h[2]] if not h[2]&0x80000000 else data[:64],program)
    except Exception as error:raise RuntimeError(f'fixture {i}') from error
    expected+=result;steps+=m.steps;visited.update(m.visited)
(HERE/'reader_inputs.bin').write_bytes(inputs);(HERE/'reader_expected.bin').write_bytes(expected)
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','reader_host.cpp','-o','reader_host.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=30)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'reader_host.exe')],input=inputs,env=env,capture_output=True,timeout=30);r.check_returncode();(HERE/'reader_actual.bin').write_bytes(r.stdout)
if r.stdout!=expected:
    at=next((i for i,(a,b) in enumerate(zip(r.stdout,expected)) if a!=b),min(len(r.stdout),len(expected)));i=max(j for j,offset in enumerate(offsets) if offset<=at);offset=offsets[i]
    report=dict(case=i,input=cases[i][0],byte=at-offset,actual_header=list(struct.unpack_from('<8I',r.stdout,offset)),expected_header=list(struct.unpack_from('<8I',expected,offset)))
    (HERE/'reader_first_failure.json').write_text(json.dumps(report,indent=2)+'\n');raise AssertionError(report)
pins=dict(program[2])
for p in (Path(__file__),HERE/'readers.hpp',HERE/'reader_oracle.py',HERE/'reader_host.cpp',oracle.base.HERE/'source_oracle.py',oracle.base.base.HERE/'source_oracle.py',oracle.base.base.SOURCE/'test_primitives.py',oracle.base.base.base.CORE):pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
coverage={hex(a):dict(words=len(data)//4,visited=sum(a<=pc<a+len(data) for pc in visited)) for a,data in [(a,(oracle.base.SOURCE/'source'/f'netcnf_{a:08x}.bin').read_bytes()) for a in (0xcb0,0x1118,0x1250,0x12d4,0x1374,0x13c4)]}
report=dict(status='passed',cases=len(cases),original_instructions=steps,compared_bytes=len(expected),actual_sha256=hashlib.sha256(r.stdout).hexdigest(),source_pins=pins,new_span_coverage=coverage,
 scope='Original readers/size/identity rotations vs native results, complete allocation, identity/counts and ordered service events. Identity and OS services are fixtures; identity short reads are separate native boundaries.')
(HERE/'reader_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='source_pins'}))
