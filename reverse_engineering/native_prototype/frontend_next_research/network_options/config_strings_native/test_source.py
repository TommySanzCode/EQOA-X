from pathlib import Path
import hashlib,json,os,random,struct,subprocess
import source_oracle as oracle
HERE=Path(__file__).resolve().parent;rng=random.Random(0x46c8);program=oracle.program()
tokens=[b'',b'plain',b'"',b'""',b'"a"',b'"a"b',b'"\\',b'"\\x"',b'"\\x1"',b'"\\Xff"',b'"\\x123"',b'"\\777"',b'"\\1234"',b'"\\a\\b\\f\\n\\r\\t\\v"',b'"\\q"',b'"a'*1+b'\x81\x40"',b'"'+b'a'*1021+b'"',b'"'+b'a'*1022,b'"'+b'\x81\x40'*510+b'"']
for value in range(256):
    if value:tokens.extend([b'"'+bytes([value])+b'"',b'"\\'+bytes([value])+b'"'])
for lead in [0x80,0x81,0x9f,0xa0,0xdf,0xe0,0xfc,0xfd]:
    for tail in [0x22,0x3f,0x40,0x7e,0x7f,0x80,0xfc,0xfd]:tokens.append(b'"'+bytes([lead,tail])+b'"')
atoms=[b'a',b'123',b'\\x1F',b'\\x',b'\\777',b'\\08',b'\\n',b'\\"',b'"',b'\\',b'\x81\x40',b'\xff',b'\0']
for _ in range(750):tokens.append(b'"'+b''.join(rng.choice(atoms) for _ in range(rng.randrange(1,40)))+rng.choice([b'"',b'',b'"extra']))
inputs=bytearray();expected=bytearray();steps=0;visited=set()
for index,token in enumerate(tokens):
    assert len(token)<1024;token+=b'\0'+rng.randbytes(1023-len(token));env=bytearray(rng.randbytes(0x870));struct.pack_into('<3I',env,0x34,rng.choice([0,1,0xffffffff]),0x400000,19)
    inputs+=env+token
    try:result,m=oracle.execute(env,token,program)
    except Exception as error:raise RuntimeError(f'fixture {index}') from error
    expected+=result;steps+=m.steps;visited.update(m.visited)
(HERE/'inputs.bin').write_bytes(inputs);(HERE/'expected.bin').write_bytes(expected)
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','host.cpp','-o','host.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=30)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'host.exe')],input=inputs,env=env,capture_output=True,timeout=30);r.check_returncode();(HERE/'actual.bin').write_bytes(r.stdout)
if r.stdout!=expected:
    at=next((i for i,(a,b) in enumerate(zip(r.stdout,expected)) if a!=b),min(len(r.stdout),len(expected)));index=at//2184
    report=dict(case=index,token_hex=tokens[index].hex(),byte=at%2184,actual_header=list(struct.unpack_from('<6I',r.stdout,index*2184)),expected_header=list(struct.unpack_from('<6I',expected,index*2184)))
    (HERE/'first_failure.json').write_text(json.dumps(report,indent=2)+'\n');raise AssertionError(report)
pins=dict(program[2])
for p in [Path(__file__),HERE/'source_oracle.py',HERE/'strings.hpp',HERE/'host.cpp',oracle.base.HERE/'source_oracle.py',oracle.base.HERE/'parser.hpp',oracle.base.SOURCE/'test_primitives.py',oracle.base.base.CORE]:pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
report=dict(status='passed',cases=len(tokens),original_instructions=steps,unique_source_words=len(visited),compared_bytes=len(expected),actual_sha256=hashlib.sha256(r.stdout).hexdigest(),source_pins=pins,
 scope='Original 46c8 quoted-value execution and complete owned environment vs native implementation. Classification and diagnostic services are explicit fixtures, not original PS2 execution.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='source_pins'}))
