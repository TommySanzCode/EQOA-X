from pathlib import Path
import ctypes,hashlib,json,os,random,struct,subprocess
import source_oracle as oracle
HERE=Path(__file__).resolve().parent;p=oracle.program();rng=random.Random(0x1c0);cases=[]
def record(type,number,file,label):
    assert len(file)<256 and len(label)<256;return struct.pack('<2I',type,number)+file.ljust(256,b'\0')+label.ljust(256,b'\0')
def make(device,labels,mask=0,first_count=None,error=0):
    c0=len(labels)if first_count is None else first_count
    counts=(c0&0xffffffff,1,1,mask);rows=b''.join(record(0,99,b'main.cnf',label)for label in labels)+record(1,1,b'dev.cnf',b'Device label')+record(2,1,b'net.cnf',b'Network label')
    profiles=[(error&0xffffffff,rng.randrange(3),rng.randrange(2),rng.randrange(5),rng.choice([0,1,127,128,255]),1,0,0)for _ in range(12)]
    return counts,device,rows,profiles
for device in (b'mc0:',b'pfs0:',b'host:',b'MC0:'):
    for labels in ([b'Combination1'],[b'none',b'Combination0',b'Combination2'],[b'Combination02',b'Combination2',b'Combination1'],[b'Combination10'],[b'Combination1']*11,[b'Combination1']*12):
        for mask in range(4):cases.append(make(device,labels,mask))
    for value in (-14,-8,0):cases.append(make(device,[],first_count=value))
    cases.append(make(device,[b'Combination1',b'Combination2'],error=-11))
for _ in range(220):
    labels=[rng.choice([b'none',b'Combination0',b'Combination1',b'Combination02',b'Combination6',b'Combination10',b'prefix 3 rest',b'Combination'+b'0004'])for _ in range(rng.randrange(1,13))]
    cases.append(make(rng.choice([b'mc0:',b'mc1:',b'pfs0:',b'host:']),labels,error=rng.choice([0,0,0,-2,-14,-15])))
for device in (b'mc0:',b'pfs0:',b'host:'):
    header,dev,rows,profiles=make(device,[b'Combination1',b'prefix-with-a-long-label 2 and-more-than-31-bytes',b'Combination02'])
    rows=rows[:3*0x208]+record(1,1,b'unrelated',b'Other device')+record(1,2,b'dev.cnf',b'Device label longer than thirty-one bytes')+record(2,1,b'unrelated',b'Other network')+record(2,2,b'net.cnf',b'Network label longer than thirty-one bytes')
    cases.append(((3,2,2,0),dev,rows,profiles))
    header,dev,rows,profiles=make(device,[b'no-digit',b'zero0']);cases.append(((2,0,0,0),dev,rows[:2*0x208],profiles))
inputs=bytearray();expected=bytearray();steps=0;visited=set()
for i,(header,device,rows,profiles)in enumerate(cases):
    image=device+b'\0'+rng.randbytes(127-len(device));rows=rows.ljust(16*0x208,b'\x5a')
    inputs+=struct.pack('<4I',*header)+image+rows+b''.join(struct.pack('<8I',*row)for row in profiles)
    try:out,m=oracle.execute(header,image,rows,profiles,p)
    except Exception as e:raise RuntimeError(f'case {i}: {header} {device}')from e
    expected+=out;steps+=m.steps;visited.update(m.visited)
(HERE/'inputs.bin').write_bytes(inputs);(HERE/'expected.bin').write_bytes(expected)
buffer=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(HERE/'host.cpp'),buffer,len(buffer));assert 0<n<len(buffer)
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror',buffer.value,'-o','host.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=30)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'host.exe')],input=inputs,capture_output=True,env=env,timeout=20);r.check_returncode();(HERE/'actual.bin').write_bytes(r.stdout)
if r.stdout!=expected:
    at=next((i for i,(a,b)in enumerate(zip(r.stdout,expected))if a!=b),min(len(r.stdout),len(expected)));i=at//11472
    failure=dict(case=i,header=cases[i][0],device=cases[i][1].hex(),byte=at%11472,actual_header=list(struct.unpack_from('<4I',r.stdout,i*11472)),expected_header=list(struct.unpack_from('<4I',expected,i*11472)))
    (HERE/'first_failure.json').write_text(json.dumps(failure,indent=2)+'\n');raise AssertionError(failure)
pins=dict(p[2])
for source in (Path(__file__),HERE/'enumeration.hpp',HERE/'host.cpp',HERE/'source_oracle.py',oracle.HERE.parent/'config_parser_native/source_oracle.py',oracle.HERE.parent/'config_environments/test_primitives.py',oracle.HERE.parent/'native_index/oracle/original_count.py',oracle.HERE.parent/'config_profiles_native/index.hpp'):
    pins[str(source)]=hashlib.sha256(source.read_bytes()).hexdigest()
coverage={}
for address in (0x88,0x1c0):
    size=(oracle.SOURCE/'source'/f'eznetcnf_{address:08x}.bin').stat().st_size;coverage[hex(address)]={'words':size//4,'visited':sum(address<=pc<address+size for pc in visited),'unvisited_words':[hex(pc)for pc in range(address,address+size,4)if pc not in visited]}
report=dict(status='passed',cases=len(cases),original_instructions=steps,compared_bytes=len(expected),actual_sha256=hashlib.sha256(r.stdout).hexdigest(),source_pins=pins,new_span_coverage=coverage,
    scope='Original EZ 1c0/88 vs descriptor/temp-buffer writes and service order. Count/list/environment, allocation, lock, libc and DMA are explicit fixtures. No network, actual target execution or PS2 runtime parity.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
