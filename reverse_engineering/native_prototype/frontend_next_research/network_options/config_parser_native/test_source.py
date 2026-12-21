"""Full owned-state comparisons for original NETCNF parser primitives."""
from pathlib import Path
import hashlib,json,os,random,struct,subprocess
import source_oracle as oracle
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
program=oracle.program();rng=random.Random(0x61144650);cases=[]
def add(kind,name,token=b'',size=0,alignment=0,cursor=oracle.ARENA+1,end=oracle.ARENA+2048):
    env=bytearray(rng.randbytes(0x870));arena=rng.randbytes(0x800)
    struct.pack_into('<III',env,8,oracle.ARENA,cursor,end)
    struct.pack_into('<4I',env,0x30,rng.choice([0,1,0xffffffff]),rng.choice([0,1,0xffffffff]),0x400000,19)
    line_end=0x40
    if kind==2:
        assert len(token)<=1023;env[0x40:0x40+len(token)]=token;line_end=0x40+len(token)
        rawtoken=rng.randbytes(1024)
    else:
        assert len(token)<1024;rawtoken=token+b'\0'+rng.randbytes(1023-len(token))
    header=[kind,size,alignment,line_end,rng.getrandbits(32),0xc001d00d,0,0]
    cases.append((name,header,bytes(env),arena,rawtoken))
for alignment in [0,1,2,3,4,7,10,11,31,32,33,36,63]:
    for offset in [0,1,3,17,511,2047]:
        for size in [0,1,4,31,2048]:add(0,f'arena_{alignment}_{offset}_{size}',size=size,alignment=alignment,cursor=oracle.ARENA+offset)
for size in [0,1,64]:add(0,f'null_cursor_{size}',size=size,cursor=0)
for s in [b'',b'0',b'00',b'07',b'08',b'09',b'0x',b'0X1',b'0x0',b'0xff',b'0xFF',b'-1',b'+1',b' 1',b'1 ',b'1#',b'4294967295',b'4294967296',b'0xffffffff',b'0x100000000',b'9'*1023,b'0'*1023]:add(1,'number_'+str(len(cases)),s)
for _ in range(320):
    value=rng.getrandbits(rng.randrange(1,128));base=rng.choice([8,10,16])
    s=(('0'+format(value,'o')) if base==8 else ('0x'+format(value,'x')) if base==16 else str(value)).encode()
    if rng.randrange(3)==0:s+=rng.choice([b'g',b'G',b'.',b'\xff',b' ',b'\t'])
    add(1,'number_random_'+str(len(cases)),s)
lines=[b'',b' ',b'\t\r\n',b'#',b'# comment',b'name value',b'name#drop',b'name #keep',b'"quoted words" tail',b'"quoted#word"#drop',b'"unfinished quote',b'\\',b'\\ ',b'a\\#b c',b'a\\ b c',b'"a\\"b" x',b'a\0hidden',b'key \xff\x81\x40',b'a '*600,b'a'*1023,b' '*1023,b'a '+b' '*1020+b'b']
for line in lines:add(2,'line_'+str(len(cases)),line[:1023])
atoms=[b'a',b'123',b'0x1f',b'"alpha beta"',b'"#quoted"',b'\\ ',b'\\#',b'"',b'\\',b'#tail',b'\x80',b'\xff',b'\0']
for _ in range(600):
    line=b''.join(rng.choice(atoms)+rng.choice([b'',b' ',b'\t',b'  ']) for _ in range(rng.randrange(1,18)))
    add(2,'line_random_'+str(len(cases)),line)
inputs=bytearray();expected=bytearray();steps=0;visited=set()
for name,header,environment,arena,token in cases:
    inputs+=struct.pack('<8I',*header)+environment+arena+token
    try:result,m=oracle.execute(header,environment,arena,token,program)
    except Exception as error:raise RuntimeError(name) from error
    expected+=result;steps+=m.steps;visited.update(m.visited)
(HERE/'inputs.bin').write_bytes(inputs);(HERE/'expected.bin').write_bytes(expected)
(HERE/'fixture_names.json').write_text(json.dumps([x[0] for x in cases],indent=2)+'\n')
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','host.cpp','-o','host.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=30)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'host.exe')],input=inputs,env=env,capture_output=True,timeout=30);r.check_returncode()
(HERE/'actual.bin').write_bytes(r.stdout)
if r.stdout!=expected:
    at=next((i for i,(a,b) in enumerate(zip(r.stdout,expected)) if a!=b),min(len(r.stdout),len(expected)))
    index=at//4240;record=dict(case=index,name=cases[index][0],byte=at%4240,actual_bytes=len(r.stdout),expected_bytes=len(expected),
        actual_header=list(struct.unpack_from('<8I',r.stdout,index*4240)),expected_header=list(struct.unpack_from('<8I',expected,index*4240)))
    (HERE/'first_failure.json').write_text(json.dumps(record,indent=2)+'\n');raise AssertionError(record)
pins=dict(program[2])
for p in [Path(__file__),HERE/'source_oracle.py',HERE/'parser.hpp',HERE/'host.cpp',oracle.SOURCE/'test_primitives.py',oracle.base.CORE]:pins[str(p)]=sha(p)
report=dict(status='passed',cases=len(cases),original_instructions=steps,unique_source_words=len(visited),compared_bytes=len(expected),
    actual_sha256=sha(HERE/'actual.bin'),source_pins=pins,
    scope='Original arena/integer/tokenizer instructions vs complete native owned state. Pure ASCII ctype, diagnostic and statement services are explicit fixtures. No original PS2 runtime or full profile parsing/service success.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='source_pins'}))
