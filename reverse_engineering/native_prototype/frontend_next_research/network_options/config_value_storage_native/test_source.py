from pathlib import Path
import hashlib,json,os,random,struct,subprocess
import source_oracle as oracle
HERE=Path(__file__).resolve().parent;rng=random.Random(0x53644a58);program=oracle.program();cases=[]
def add(kind,tokens,cursor=0x520080,tail=False,count=None,offset=0x40):
    env=bytearray(rng.randbytes(0x870));arena=bytearray(rng.randbytes(0x800));struct.pack_into('<2I',env,0xc,cursor,0x520800)
    struct.pack_into('<4I',env,0x30,rng.choice([0,1,0xffffffff]),rng.choice([0,1,0xffffffff]),0x400000,19)
    struct.pack_into('<2I',arena,8,0x520030 if tail else 0,0x520030 if tail else 0);struct.pack_into('<2I',arena,0x30,0,0)
    at=offset
    for i,token in enumerate(tokens):
        assert at+len(token)<0x440;env[at:at+len(token)+1]=token+b'\0';struct.pack_into('<I',env,0x844+4*i,0x510000+at);at+=len(token)+1
    struct.pack_into('<I',env,0x840,len(tokens) if count is None else count&0xffffffff)
    cases.append(([kind,0x510000+offset,0x520008,0],env,arena))
texts=[b'',b'hello',b'""',b'"a b"',b'"\\x41"',b'"\\000tail"',b'"\\777"',b'"unterminated',b'"bad"extra',b'"\x81\x40"',b'\xff'*128,b'"'+b'a'*1021+b'"']
for kind in (0,1):
    for text in texts:
        for cursor in (0,0x520080,0x5207f0):add(kind,[text],cursor)
for kind in (0,1):
    for _ in range(160):
        text=bytes(rng.choice(b'ab012# \\"') for _ in range(rng.randrange(0,140)))
        if kind:text=b'"'+text+b'"'
        add(kind,[text],rng.choice([0x520080,0x520081,0x520700]),offset=0x40+rng.randrange(0,32))
for n in range(-1,11):
    for tail in (False,True):
        for cursor in (0,0x520080,0x5207f0):add(2,[f'token{i}'.encode() for i in range(max(0,n))],cursor,tail,n)
for _ in range(220):
    tokens=[bytes(rng.choice(b'ab01# \\"') for _ in range(rng.randrange(0,40))) for _ in range(rng.randrange(1,11))]
    add(2,tokens,rng.choice([0x520080,0x520081,0x520700]),bool(rng.randrange(2)))
inputs=bytearray();expected=bytearray();steps=0;visited=set()
for i,(header,env,arena) in enumerate(cases):
    inputs+=struct.pack('<4I',*header)+env+arena
    try:result,m=oracle.execute(header,env,arena,program)
    except Exception as error:raise RuntimeError(f'fixture {i}') from error
    expected+=result;steps+=m.steps;visited.update(m.visited)
(HERE/'inputs.bin').write_bytes(inputs);(HERE/'expected.bin').write_bytes(expected)
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','host.cpp','-o','host.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=30)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'host.exe')],input=inputs,env=env,capture_output=True,timeout=30);r.check_returncode();(HERE/'actual.bin').write_bytes(r.stdout)
if r.stdout!=expected:
    at=next((i for i,(a,b) in enumerate(zip(r.stdout,expected)) if a!=b),min(len(r.stdout),len(expected)));i=at//4240
    report=dict(case=i,byte=at%4240,input_header=cases[i][0],actual_header=list(struct.unpack_from('<8I',r.stdout,i*4240)),expected_header=list(struct.unpack_from('<8I',expected,i*4240)))
    (HERE/'first_failure.json').write_text(json.dumps(report,indent=2)+'\n');raise AssertionError(report)
pins=dict(program[2])
for p in [Path(__file__),HERE/'source_oracle.py',HERE/'storage.hpp',HERE/'host.cpp',oracle.base.HERE/'source_oracle.py',oracle.base.HERE/'strings.hpp',oracle.base.base.HERE/'source_oracle.py',oracle.base.base.HERE/'parser.hpp',oracle.base.base.SOURCE/'test_primitives.py',oracle.base.base.base.CORE]:pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
report=dict(status='passed',cases=len(cases),original_instructions=steps,unique_source_words=len(visited),compared_bytes=len(expected),actual_sha256=hashlib.sha256(r.stdout).hexdigest(),source_pins=pins,
 scope='Original 4a58/4abc/5364 plus allocator/quoted-value instructions vs complete native environment/arena. Pure library services are fixtures. No actual file/profile connection.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='source_pins'}))
