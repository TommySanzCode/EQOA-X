from pathlib import Path
import ctypes,hashlib,json,os,random,struct,subprocess
import source_oracle as oracle
HERE=Path(__file__).resolve().parent;p=oracle.program();rng=random.Random(0x24c8);cases=[]
index=b'0,1,main.cnf,Combination1\n0,2,two.cnf,Combination02\n1,3,device.cnf,Device\n2,4,network.cnf,Network\n'
for device in (b'mc0:',b'pfs0:/custom',b'host:/index.cnf',b'bad',b''):
    for type,label in ((0,b'Profile1'),(0,b'Combination02'),(0,b'Combination0'),(0,b'Combination1001'),(0,b'Combination12345'),(1,b'Device'),(2,b'Network'),(-1,b'Other')):
        for load in (-14,-3,0,len(index)):
            for null in (False,True):cases.append((device,type,label,null,index,load,0))
for _ in range(250):
    rows=[]
    for _ in range(rng.randrange(0,9)):
        fields=[str(rng.randrange(3)).encode(),str(rng.randrange(1,11)).encode(),rng.choice([b'main.cnf',b'path:main.cnf',b'',b'second.cnf']),rng.choice([b'Combination1',b'Combination02',b'Device',b'Network',b''])]
        rows.append(b','.join(fields[:rng.randrange(1,5)])+rng.choice([b'\n',b'\r\n']))
    doc=b''.join(rows);type=rng.randrange(3);label=rng.choice([b'Combination1',b'Profile02',b'Combination6',b'Combination7'])if type==0 else rng.choice([b'Device',b'Network',b''])
    cases.append((rng.choice([b'mc0:',b'pfs0:',b'host:/index']),type,label,False,doc,len(doc),rng.choice([0,-2,-14,-15])))
inputs=bytearray();expected=bytearray();steps=0;visited=set()
for i,(device,type,label,null,doc,load,returned)in enumerate(cases):
    header=(type&0xffffffff,int(null),load&0xffffffff,returned&0xffffffff)
    def image(text):return text+b'\0'+rng.randbytes(4095-len(text))
    di,la,do=image(device),image(label),image(doc);env=rng.randbytes(0x870);memory=rng.randbytes(0x3800)
    inputs+=struct.pack('<4I',*header)+di+la+do+env+memory
    try:output,m=oracle.execute(header,di,la,do,env,memory,p)
    except Exception as error:raise RuntimeError(f'fixture {i}: {cases[i]}')from error
    expected+=output;steps+=m.steps;visited.update(m.visited)
(HERE/'inputs.bin').write_bytes(inputs);(HERE/'expected.bin').write_bytes(expected)
buffer=ctypes.create_unicode_buffer(32768);length=ctypes.windll.kernel32.GetShortPathNameW(str(HERE/'host.cpp'),buffer,len(buffer));assert 0<length<len(buffer)
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror',buffer.value,'-o','host.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=30)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'host.exe')],input=inputs,env=env,capture_output=True,timeout=15);r.check_returncode();(HERE/'actual.bin').write_bytes(r.stdout)
if r.stdout!=expected:
    at=next((i for i,(a,b)in enumerate(zip(r.stdout,expected))if a!=b),min(len(r.stdout),len(expected)));i=at//16708
    failure=dict(case=i,fixture=[x.hex()if isinstance(x,bytes)else x for x in cases[i]],byte=at%16708,actual_header=list(struct.unpack_from('<2I',r.stdout,i*16708)),expected_header=list(struct.unpack_from('<2I',expected,i*16708)))
    (HERE/'first_failure.json').write_text(json.dumps(failure,indent=2)+'\n');raise AssertionError(failure)
pins=dict(p[2])
for source in (Path(__file__),HERE/'lookup.hpp',HERE/'host.cpp',HERE/'source_oracle.py',HERE.parent/'config_profiles_native/index.hpp',HERE.parent/'config_environments/primitives.hpp'):pins[str(source)]=hashlib.sha256(source.read_bytes()).hexdigest()
coverage={}
for address in (0x15c4,0x24c8):
    size=(oracle.SOURCE/'source'/f'netcnf_{address:08x}.bin').stat().st_size;coverage[hex(address)]={'words':size//4,'visited':sum(address<=pc<address+size for pc in visited)}
report=dict(status='passed',cases=len(cases),original_instructions=steps,compared_bytes=len(expected),actual_sha256=hashlib.sha256(r.stdout).hexdigest(),source_pins=pins,new_span_coverage=coverage,
    scope='Original 24c8 and its path/canonical/type/field/line dependencies. Index acquisition/free and 6c80 are declared services. All environment/global writes and service ordering compared; no PS2 runtime observation.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
