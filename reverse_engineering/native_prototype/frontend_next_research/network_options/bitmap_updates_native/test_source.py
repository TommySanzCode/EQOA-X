"""Original Bitmap dirty/color/geometry/UV instructions vs full canonical native bytes.
Inherited Primitive is an isolated recording/mutating service here; real retained
scene integration and target execution are recorded separately.
"""
from pathlib import Path
import ctypes,hashlib,importlib.util,itertools,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host';HOST.mkdir(exist_ok=True);sys.path.insert(0,str(BASE/'initial_composition_contract'))
def load(n,p):s=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
base=load('bitmap_updates_machine',BASE/'initial_composition_contract/original_runner.py');source=load('bitmap_updates_words',BASE/'background_widget_contract/source_tools.py');words,assembly,refs,_=source.listing()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
pins={str(p):sha(p)for p in(Path(__file__),HERE/'update.cpp',HERE/'update.hpp',HERE/'bridge.cpp',BASE/'background_widget_contract/source_tools.py',BASE/'initial_composition_contract/original_runner.py',BASE/'initial_composition_contract/source_tools.py',BASE/'focus_navigation_contract/original.py',BASE/'focus_navigation_contract/navigation_model.py',BASE/'focus_navigation_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py',source.ELF)}
for relative,h in refs.items():p=BASE/'background_widget_contract'/relative;assert sha(p)==h;pins[str(p)]=h
def short(p):
 buf=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),buf,len(buf));assert 0<n<len(buf);return buf.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
c=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',short(HERE/'update.cpp'),short(HERE/'bridge.cpp'),'-o',str(HOST/'update.dll')],env=env,capture_output=True,text=True);(HOST/'compile.log').write_text(c.stdout+c.stderr,encoding='utf-8',newline='\n')
if c.returncode:print(c.stdout+c.stderr)
c.check_returncode();dllpath=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HOST/'update.dll'));lib.bitmap_updates_run.argtypes=[ctypes.POINTER(ctypes.c_uint8)]*2;lib.bitmap_updates_run.restype=ctypes.c_uint
OBJ=0x2100000;SIZE=0xec0;OUT=32+SIZE+16;rng=random.Random(0x15e884);cases=[]
def image(bank=0):
 data=bytearray(rng.randbytes(SIZE))
 for at,v in((0x4ec,bank),(0x618,255),(0x5ac,321),(0x5b0,237),(0xe80,1000),(0xea4,0),(0xe98,0),(0xe78,20),(0xe7c,20),(0xe88,0),(0xe8c,0)):struct.pack_into('<I',data,at,v)
 return data
def add(entry,data,mode=0):cases.append(struct.pack('<3I',entry,mode,0x1565f4 if len(cases)%2 else 0x700100)+data)
for bank,opacity in itertools.product((0,1),(0,1,127,128,254,255,256,65535,0x7fffffff,0x80000000,0xffffffff)):
 data=image(bank);struct.pack_into('<I',data,0x618,opacity);add(0x15e7cc,data)
for bank,fx,fy,n in itertools.product((0,1),(0,1,0xffffffff),(0,1,0x80000000),(0,1,20,255,1024,0x7fffffff,0x80000000,0xffffffff)):
 data=image(bank)
 for at,v in((0xe88,fx),(0xe8c,fy),(0xe78,n),(0xe7c,n^0x55aa)):struct.pack_into('<I',data,at,v)
 add(0x15eaf4,data)
for i in range(512):
 data=image(i%2)
 for at,v in((0x5ac,rng.choice((0,1,2,3,17,320,641,0x7fffffff,0x80000000,0xffffffff))),(0x5b0,rng.choice((0,1,2,3,17,320,641,0x7fffffff,0x80000000,0xffffffff))),(0xe80,rng.choice((1,333,999,1000,2000,1000000))),(0xea4,rng.choice((0,1,2,3,0x80000000,0xffffffff))),(0xe98,rng.choice((0,1,7,0xffffffff,0x80000000))),(0xe88,rng.randrange(2)),(0xe8c,rng.randrange(2))):struct.pack_into('<I',data,at,v)
 add(0x15e884 if i%2 else 0x15e870,data)
for bank,orientation,mode in itertools.product((0,1),(0,1,2,3,0x80000000,0xffffffff),range(5)):
 data=image(bank);struct.pack_into('<I',data,0xea4,orientation);add(0x15dbbc,data,mode)
# Height collapse must bypass aspect division, offsets and margin fitting.
for height,entry in itertools.product((0,1,0x80000000,0xffffffff),(0x15e884,0x15dbbc)):
 data=image();struct.pack_into('<I',data,0x5b0,height);struct.pack_into('<I',data,0xe80,0);add(entry,data)
program={a:w for a,w in words.items()if not 0x1565f4<=a<0x15662c};instructions=total=0;digest=hashlib.sha256();inputs=hashlib.sha256()
for index,payload in enumerate(cases):
 entry,mode,parent=struct.unpack_from('<3I',payload);m=base.Machine();m.words=program;m.write(OBJ,payload[12:]);m.store(0x1c4288,4,parent);trace=[]
 def service(pc):
  assert pc in(0x1565f4,0x700100),hex(pc);trace.extend([pc,0x60000,m.load(OBJ+0x4ec,4),m.load(OBJ+0x5a0,4)])
  if mode==1:m.store(OBJ+0x4ec,4,m.load(OBJ+0x4ec,4)^1)
  if mode==2:
   for at,v in((0x5a0,0xfffff123),(0x5b0,777),(0x5ac,313),(0xea4,2),(0xe80,1000)):m.store(OBJ+at,4,v)
  if mode==3:m.write(OBJ+0x5c0,b'\xe7'*16);m.store(OBJ+0x618,4,0xffffffff)
  if mode==4:m.store(OBJ+0xe88,4,1);m.store(OBJ+0xe8c,4,0xffffffff);m.store(OBJ+0xe9c,4,0xffffffff)
 m.api=service;_,steps=m.invoke(entry,OBJ);instructions+=steps;n=len(trace)//4
 color=16 if entry in(0x15dbbc,0x15e7cc)else 0;xy=8 if entry in(0x15dbbc,0x15e870,0x15e884)else 0;uv=8 if entry!=0x15e7cc else 0
 want=struct.pack('<8I',0,0,n,color,xy,uv,0,n)+m.bytes(OBJ,SIZE)+struct.pack('<4I',*(trace or[0]*4))
 out=(ctypes.c_uint8*OUT)();lib.bitmap_updates_run((ctypes.c_uint8*len(payload)).from_buffer_copy(payload),out);got=bytes(out)
 if got!=want:
  for name,data in(('actual',got),('expected',want),('input',payload)):(HOST/f'failure.{name}.bin').write_bytes(data)
  raise AssertionError(dict(case=index,entry=hex(entry),mode=mode,byte=next(i for i,(a,b)in enumerate(zip(got,want))if a!=b)))
 total+=len(got);digest.update(got);inputs.update(payload)
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',cases=len(cases),original_instructions=instructions,compared_bytes=total,compared_sha256=digest.hexdigest(),inputs_sha256=inputs.hexdigest(),source_pins=pins,scope=__doc__+' Exact32-bit wrap, signed division/truncation,16-bit coordinates and full64-bit UV masks. Zero-height collapse preserves source early path. All orientation selectors, flips, both banks, extreme words and callback changes. No GPU/pixel/hardware or PS2 runtime claim.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
