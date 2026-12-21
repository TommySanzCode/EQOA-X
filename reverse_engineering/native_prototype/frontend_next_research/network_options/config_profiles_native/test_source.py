from pathlib import Path
import ctypes,hashlib,json,os,random,struct,subprocess
import source_oracle as oracle
HERE=Path(__file__).resolve().parent;rng=random.Random(0x19ac2110);program=oracle.program();cases=[]
for name in (b'',b'mc',b'mc0',b'mc0:',b'mc1:/old',b'mcfoo:trailing',b'pfs0:/old',b'other:/file',b':',b'MC0:',b'pfs',b'mcx:y:z',b'\xff:/x'):cases.append((0,0,name))
for line in (b'',b'\n',b'\r\n',b'a,b,c,d',b'a\r,b,c\n',b'a\n,b,c',b',,,,',b'first\nnext',b'no comma',b'\xff,\x81\x40,end'):
    for ordinal in (-1,0,1,2,3,4,8):cases.append((1,ordinal,line))
    cases.append((2,0,line))
for line in (b'',b'\n',b'\r\n',b'0,1,file,Combination1',b'1,1,file,Device',b'2,1,file,Network',b'-1,x',b' +12stuff,x',b'2147483647,x',b'-2147483648,x',b'invalid,x'):
    for requested in (-1,0,1,2,12,2147483647,-2147483648):cases.append((3,requested,line))
for _ in range(400):
    kind=rng.randrange(4)
    if kind==0:line=bytes(rng.choice(b'mcpsfa:/\\012')for _ in range(rng.randrange(0,80)));arg=0
    elif kind==3:line=(str(rng.randrange(-2147483648,2147483648)) if rng.randrange(3)else 'nondigit').encode()+b',rest\n';arg=rng.choice([-1,0,1,2])
    else:line=bytes(rng.choice(b'ab01,\n\r\\\xff')for _ in range(rng.randrange(0,180)));arg=rng.randrange(-1,6)
    cases.append((kind,arg,line))
inputs=bytearray();expected=bytearray();steps=0;visited=set()
for i,(kind,arg,line)in enumerate(cases):
    text=line+b'\0'+rng.randbytes(4095-len(line));h=[kind,arg&0xffffffff];inputs+=struct.pack('<2I',*h)+text
    try:result,m=oracle.execute(h,text,program)
    except Exception as error:raise RuntimeError(f'fixture {i}')from error
    expected+=result;steps+=m.steps;visited.update(m.visited)
(HERE/'inputs.bin').write_bytes(inputs);(HERE/'expected.bin').write_bytes(expected)
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
buffer=ctypes.create_unicode_buffer(32768);size=ctypes.windll.kernel32.GetShortPathNameW(str(HERE/'host.cpp'),buffer,len(buffer));assert 0<size<len(buffer)
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror',buffer.value,'-o','host.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=30)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'host.exe')],input=inputs,env=env,capture_output=True,timeout=30);r.check_returncode();(HERE/'actual.bin').write_bytes(r.stdout)
if r.stdout!=expected:
    at=next((i for i,(a,b)in enumerate(zip(r.stdout,expected))if a!=b),min(len(r.stdout),len(expected)));i=at//12296
    report=dict(case=i,kind=cases[i][0],argument=cases[i][1],line_hex=cases[i][2].hex(),byte=at%12296,actual_header=list(struct.unpack_from('<2I',r.stdout,i*12296)),expected_header=list(struct.unpack_from('<2I',expected,i*12296)))
    (HERE/'first_failure.json').write_text(json.dumps(report,indent=2)+'\n');raise AssertionError(report)
pins=dict(program[2])
for p in (Path(__file__),HERE/'index.hpp',HERE/'source_oracle.py',HERE/'host.cpp',oracle.base.HERE/'path_oracle.py',oracle.base.base.HERE/'source_oracle.py',oracle.base.base.base.HERE/'source_oracle.py',oracle.base.base.base.base.HERE/'source_oracle.py',HERE.parent/'config_files_native/paths.hpp',HERE.parent/'native_index/index_count.hpp'):pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
source=oracle.base.base.base.base.SOURCE;coverage={hex(a):dict(words=len(data)//4,visited=sum(a<=pc<a+len(data)for pc in visited))for a,data in [(a,(source/'source'/f'netcnf_{a:08x}.bin').read_bytes())for a in (0x19ac,0x1b64,0x1b18,0x2110)]}
report=dict(status='passed',cases=len(cases),original_instructions=steps,compared_bytes=len(expected),actual_sha256=hashlib.sha256(r.stdout).hexdigest(),source_pins=pins,new_span_coverage=coverage,scope='Original path normalization/field/line/type helpers vs complete native owned buffers. Representable decimal and string library services remain fixtures; no enumeration success.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
