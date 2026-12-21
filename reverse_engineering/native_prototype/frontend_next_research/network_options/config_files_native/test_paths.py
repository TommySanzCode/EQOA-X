from pathlib import Path
import hashlib,json,os,random,struct,subprocess
import path_oracle as oracle
HERE=Path(__file__).resolve().parent;program=oracle.program();rng=random.Random(0x8f0063e4);cases=[]
bases=[None,b'',b'a',b'/',b'\\',b':',b'mc0:',b'mc0:/',b'mc0:/BWNETCNF/BWNETCNF',b'pfs0:/etc/network/net.db',b'dir/file',b'dir\\file',b'name',b'one:two/three',b'abc:def:ghi']
paths=[None,b'',b'x',b'/x',b'\\x',b'a/b',b'a\\b',b'mc1:/file',b'a:b',b':',b'../file',b'\\',b'/',b'\xff\x81\x40']
for kind in (0,1):
    for base in bases:
        for path in paths:
            for cursor in ([0x520001,0x5207ff] if kind else [0x520001]):cases.append((kind,base,path,cursor))
for _ in range(500):
    base=bytes(rng.choice(b'ab:/\\012') for _ in range(rng.randrange(1,90)))
    path=bytes(rng.choice(b'xy:/\\678') for _ in range(rng.randrange(1,90)))
    cases.append((rng.randrange(2),base,path,rng.choice([0,0x520001,0x5207f0])))
inputs=bytearray();expected=bytearray();steps=0;visited=set()
for i,(kind,base,path,cursor) in enumerate(cases):
    environment=bytearray(rng.randbytes(0x870));arena=rng.randbytes(0x800)
    base_raw=(base or b'')+b'\0';base_raw+=rng.randbytes(4096-len(base_raw));path_raw=(path or b'')+b'\0';path_raw+=rng.randbytes(4096-len(path_raw))
    header=[kind,oracle.BASE if base is not None else 0,oracle.PATH if path is not None else 0,0]
    struct.pack_into('<I',environment,0,header[1]);struct.pack_into('<2I',environment,0xc,cursor,oracle.ARENA+2048);struct.pack_into('<I',environment,0x30,rng.choice([0,1,0xffffffff]))
    inputs+=struct.pack('<4I',*header)+environment+arena+base_raw+path_raw
    try:result,m=oracle.execute(header,environment,arena,base_raw,path_raw,program)
    except Exception as error:raise RuntimeError(f'fixture {i}') from error
    expected+=result;steps+=m.steps;visited.update(m.visited)
(HERE/'path_inputs.bin').write_bytes(inputs);(HERE/'path_expected.bin').write_bytes(expected)
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','path_host.cpp','-o','path_host.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=30)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'path_host.exe')],input=inputs,env=env,capture_output=True,timeout=30);r.check_returncode();(HERE/'path_actual.bin').write_bytes(r.stdout)
if r.stdout!=expected:
    at=next((i for i,(a,b) in enumerate(zip(r.stdout,expected)) if a!=b),min(len(r.stdout),len(expected)));i=at//8320
    record=dict(case=i,kind=cases[i][0],base_hex=cases[i][1].hex() if cases[i][1] is not None else None,path_hex=cases[i][2].hex() if cases[i][2] is not None else None,byte=at%8320,actual_header=list(struct.unpack_from('<4I',r.stdout,i*8320)),expected_header=list(struct.unpack_from('<4I',expected,i*8320)))
    (HERE/'path_first_failure.json').write_text(json.dumps(record,indent=2)+'\n');raise AssertionError(record)
pins=dict(program[2])
for p in (Path(__file__),HERE/'paths.hpp',HERE/'path_oracle.py',HERE/'path_host.cpp',oracle.base.HERE/'source_oracle.py',oracle.base.HERE/'storage.hpp',oracle.base.base.HERE/'source_oracle.py',oracle.base.base.base.HERE/'source_oracle.py'):
    pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
coverage={hex(a):dict(words=len(data)//4,visited=sum(a<=pc<a+len(data) for pc in visited)) for a,data in [(a,(oracle.base.base.base.SOURCE/'source'/f'netcnf_{a:08x}.bin').read_bytes()) for a in (0x63e4,0x8f00)]}
report=dict(status='passed',cases=len(cases),original_instructions=steps,compared_bytes=len(expected),actual_sha256=hashlib.sha256(r.stdout).hexdigest(),source_pins=pins,new_span_coverage=coverage,scope='Original 8f00/63e4 including real original allocator/copy into arena, complete owned environment/arena/output. External string library calls are fixtures; no actual storage service.')
(HERE/'path_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='source_pins'}))
