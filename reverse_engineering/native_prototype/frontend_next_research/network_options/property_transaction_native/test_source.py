from pathlib import Path
import ctypes,hashlib,json,os,random,struct,subprocess
import source_oracle as oracle
HERE=Path(__file__).resolve().parent;rng=random.Random(0x14c93c);m=oracle.Machine();inputs=bytearray();expected=bytearray();steps=0;fixtures=[]
def put(b,at,value):struct.pack_into('<I',b,at,value)
for i in range(420):
    mode=i%5;first=rng.choice([0x100,0x600,0x880]if mode==3 else [0x100,0x101,0x600,0x603,0x880,0x889]);fail=(i//5)%6;null=(i//30)%2;second=first-0x20
    header=[first,mode,fail,null,rng.getrandbits(32),rng.getrandbits(32),rng.getrandbits(32),rng.getrandbits(32)]
    live=bytearray(rng.randbytes(0x1000));classes=bytearray(rng.randbytes(0x400));heap=rng.randbytes(0x3000);put(live,0x4c,oracle.CLASS);put(classes,0x44,first);put(classes,0x244,second);put(classes,0xc8,0x3000000);put(classes,0x2c8,0x3000100)
    inputs+=struct.pack('<8I',*header)+live+classes+heap;out,count=oracle.execute(header,live,classes,heap,m);expected+=out;steps+=count;fixtures.append(header)
(HERE/'inputs.bin').write_bytes(inputs);(HERE/'expected.bin').write_bytes(expected)
def short(p):
    b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',short(HERE/'transaction.cpp'),short(HERE/'host.cpp'),'-o','host.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=30)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'host.exe'),str(HERE/'inputs.bin'),str(HERE/'actual.bin')],cwd=HERE,env=env,capture_output=True,text=True,timeout=20)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();actual=(HERE/'actual.bin').read_bytes()
if actual!=expected:
    at=next((i for i,(a,b)in enumerate(zip(actual,expected))if a!=b),min(len(actual),len(expected)));case=at//17632;failure=dict(case=case,byte=at%17632,fixture=fixtures[case],actual_header=list(struct.unpack_from('<8I',actual,case*17632)),expected_header=list(struct.unpack_from('<8I',expected,case*17632)))
    (HERE/'first_failure.json').write_text(json.dumps(failure,indent=2)+'\n');raise AssertionError(failure)
pins=dict(m.pins)
for p in (Path(__file__),HERE/'source_oracle.py',HERE/'transaction.hpp',HERE/'transaction.cpp',HERE/'host.cpp',oracle.BASE/'widget_property_lifecycle_contract/original.py',oracle.BASE/'initial_input_contract/original_integer.py'):pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
report=dict(status='passed',cases=len(fixtures),original_instructions=steps,compared_bytes=len(actual),actual_sha256=hashlib.sha256(actual).hexdigest(),source_pins=pins,
    original_span=dict(words=61,visited=sum(pc in m.words.visited for pc in range(0x14c93c,0x14ca30,4)),unvisited=[hex(pc)for pc in range(0x14c93c,0x14ca30,4)if pc not in m.words.visited]),
    scope='Original 14c93c allocation/copies/application/notification/release vs complete live/class/temporary images, service order and 64-bit result. Allocation, pure memcpy, apply, virtual notifications and failures are declared fixtures; no integrated scene or PS2 runtime parity.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
