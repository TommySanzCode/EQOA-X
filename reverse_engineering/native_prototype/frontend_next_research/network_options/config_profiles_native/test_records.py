from pathlib import Path
import ctypes,hashlib,json,os,random,struct,subprocess
import records_oracle as oracle
HERE=Path(__file__).resolve().parent;program=oracle.program();rng=random.Random(0x2344);cases=[]
texts=[b'',b'\n',b'0,1,file,Combination1\n1,2,dev,Device\n2,3,net,Network\n',b'0\n0,7\n0,8,partial\n0,9,final,Combination2\n',b'0,1,,\n',b'invalid\n',b'0,1,main,Combination001\r\n',b'0,1,main,Combination2',b'0,1,file,first\rhidden\n0,2,second,label\n']
for text in texts:
    for type in (-1,0,1,2):
        for listing in (False,True):cases.append((text,type,listing))
for _ in range(300):
    rows=[]
    for _ in range(rng.randrange(0,12)):
        fields=[str(rng.randrange(-1,4)).encode(),str(rng.randrange(-100,100)).encode(),rng.choice([b'main.cnf',b'dev.cnf',b'net.cnf',b'']),rng.choice([b'Combination1',b'Combination02',b'Device',b'Network',b''])]
        rows.append(b','.join(fields[:rng.randrange(1,5)])+rng.choice([b'\n',b'\r\n']))
    cases.append((b''.join(rows),rng.randrange(-1,3),bool(rng.randrange(2))))
inputs=bytearray();expected=bytearray();steps=0;visited=set()
for i,(text,type,listing)in enumerate(cases):
    image=text+b'\0'+rng.randbytes(4095-len(text));inputs+=struct.pack('<2I',type&0xffffffff,int(listing))+image
    try:result,m=oracle.execute(image,type,listing,program)
    except Exception as error:raise RuntimeError(f'fixture {i}')from error
    expected+=result;steps+=m.steps;visited.update(m.visited)
(HERE/'records_inputs.bin').write_bytes(inputs);(HERE/'records_expected.bin').write_bytes(expected)
buffer=ctypes.create_unicode_buffer(32768);length=ctypes.windll.kernel32.GetShortPathNameW(str(HERE/'records_host.cpp'),buffer,len(buffer));assert 0<length<len(buffer)
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror',buffer.value,'-o','records_host.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=30)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'records_host.exe')],input=inputs,env=env,capture_output=True,timeout=15);r.check_returncode();(HERE/'records_actual.bin').write_bytes(r.stdout)
if r.stdout!=expected:
    at=next((i for i,(a,b)in enumerate(zip(r.stdout,expected))if a!=b),min(len(r.stdout),len(expected)));i=at//10376
    failure=dict(case=i,line_hex=cases[i][0].hex(),type=cases[i][1],listing=cases[i][2],byte=at%10376,actual_header=list(struct.unpack_from('<2I',r.stdout,i*10376)),expected_header=list(struct.unpack_from('<2I',expected,i*10376)))
    (HERE/'records_first_failure.json').write_text(json.dumps(failure,indent=2)+'\n');raise AssertionError(failure)
pins=dict(program[2])
for p in (Path(__file__),HERE/'records.hpp',HERE/'records_host.cpp',HERE/'records_oracle.py',HERE/'source_oracle.py',HERE/'index.hpp'):pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
source=oracle.base.base.base.base.base.SOURCE;span=(source/'source/netcnf_00002344.bin').read_bytes()
report=dict(status='passed',cases=len(cases),original_instructions=steps,compared_bytes=len(expected),actual_sha256=hashlib.sha256(r.stdout).hexdigest(),source_pins=pins,new_span_coverage=dict(words=len(span)//4,visited=sum(0x2344<=pc<0x2344+len(span)for pc in visited)),scope='Original 2344 plus path/type/field/line instructions vs complete native record/scratch/path writes. File loading/cleanup/library services are fixtures; malformed matched rows retain original partial-write behavior.')
(HERE/'records_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
