"""Original root maintenance/draw ordering; event pump and painters are explicit services."""
from pathlib import Path
import csv,ctypes,hashlib,importlib.util,itertools,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def load(name,path):s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
elf=load('root_frame_elf',BASE/'initial_input_contract/source_pin.py');integer=load('root_frame_integer',BASE/'initial_input_contract/original_integer.py');raw=elf.original();words={};pins={}
for relative in('cursor_routing_contract/export_01','cursor_routing_contract/export_02'):
 folder=BASE/relative;entries={int(r['address'],16)for r in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t')};active=False
 for r in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
  pc=int(r['address'],16)
  if pc in entries:active=pc in(0x14f3d0,0x14f4c4,0x14f5b4)
  if active:b=bytes.fromhex(r['bytes']);assert len(b)==4 and b==elf.raw(raw,pc,4);words[pc]=int.from_bytes(b,'little')
 for name in('instructions.tsv','functions.tsv','decompiled.c'):p=folder/name;pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
for p in(Path(__file__),HERE/'frame.cpp',HERE/'frame.hpp',HERE/'bridge.cpp',BASE/'live_geometry_native/geometry.hpp',BASE/'initial_input_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py',elf.ELF):pins[str(p)]=sha(p)
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',short(HERE/'frame.cpp'),short(HERE/'bridge.cpp'),'-o',str(HERE/'host.dll')],env=env,capture_output=True,text=True);(HERE/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();dll_directory=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HERE/'host.dll'));lib.root_frame_run.argtypes=[ctypes.POINTER(ctypes.c_ubyte)]*2;lib.root_frame_run.restype=ctypes.c_uint
SIZE=0x5000;OUT=SIZE+920;rng=random.Random(0x14f3d0);cases=[]
def fixture(entry,mode=0,at=0,variant=0):
 b=bytearray(rng.randbytes(SIZE))
 def put(a,v):struct.pack_into('<I',b,a-0x60000,v&0xffffffff)
 end=0x609b4;put(end,end);put(end+4,end);put(0x604ec,0);put(0x609b0,0x78000);put(0x600a4,1);put(0x60990,1);put(0x60994,2);put(0x60980,1)
 for child in(0x62000,0x63000,0x64000):put(child+0xac,0);put(child+0xb4,0);put(child+0xb0,0)
 if variant:
  nodes=(0x64500,0x64520);put(end,nodes[0]);put(end+4,nodes[1])
  for i,node in enumerate(nodes):put(node,nodes[i+1]if i==0 else end);put(node+4,end if i==0 else nodes[0]);put(node+8,(0x62000,0x63000)[i])
  for i,child in enumerate((0x62000,0x63000)):
   put(child+0xac,(variant+i)&1);put(child+0xb4,1 if variant==4 else 0);put(child+0xb0,1 if variant in(2,3,5)else 0)
 return struct.pack('<5I',entry,mode,at,0x700010,0x700020)+b,put,b
for entry,shown,bank,count,active,special,head in itertools.product((0x14f3d0,0x14f4c4),(0,1),(0,1),(0,1,2,0xffffffff),(0,1),(0,1),(0,1)):
 payload,put,b=fixture(entry);put(0x600a4,shown);put(0x604ec,bank);put(0x60994,count);put(0x60990,active);put(0x60980,special);put(0x609b0,0x78000 if head else 0);cases.append(payload[:20]+b)
for entry,variant,mode,at in itertools.product((0x14f3d0,0x14f4c4,0x14f5b4),range(1,6),range(1,6),range(1,4)):
 payload,_,_=fixture(entry,mode,at,variant);cases.append(payload)
m=integer.Machine(words);expected=bytearray();actual=bytearray();inputs=bytearray();steps=0
for index,payload in enumerate(cases):
 entry,mode,at,normal,alternate=struct.unpack_from('<5I',payload);m.memory={};m.r=[0]*32;m.steps=0;m.hi=m.lo=0
 for i,v in enumerate(payload[20:]):m.memory[0x60000+i]=v
 m.store(0x1c2d7c,4,normal);m.store(0x1c2d80,4,alternate);trace=[]
 def service(pc):
  if pc==0x151524:
   head,obj=m.r[4]&0xffffffff,m.r[5]&0xffffffff;args=[m.load(m.r[6]+i*4,4)for i in range(3)];trace.extend((pc,head,obj,3,*args))
  else:
   assert pc in(0x14f668,0x171828,0x11b728,0x14b628,0x700010,0x700020,0x700030,0x700040),hex(pc)
   count=1 if pc==0x14b628 else 0;trace.extend((pc,m.r[4]&0xffffffff,0,count,m.r[5]&0xffffffff if count else 0,0,0))
  n=len(trace)//7
  if n==at:
   if mode==1:m.store(0x600a4,4,m.load(0x600a4,4)^1);m.store(0x60990,4,1);m.store(0x60994,4,2)
   elif mode==2:m.store(0x1c2d7c,4,0x700030);m.store(0x1c2d80,4,0x700040);m.store(0x605d4,4,0xfffffff0)
   elif mode==3:
    for a,v in((0x64528,0x64000),(0x640ac,1),(0x640b4,0),(0x640b0,1)):m.store(a,4,v)
   elif mode==4:m.store(0x609b0,4,0);m.store(0x604ec,4,m.load(0x604ec,4)^1)
   elif mode==5:m.store(0x605a0,4,0x80000000);m.store(0x60998,4,0x7fffffff)
 m.api=service;m.invoke(entry,0x60000);want=struct.pack('<6I',0,0,len(trace)//7,len(trace)//7,m.load(0x1c2d7c,4),m.load(0x1c2d80,4))+struct.pack('<224I',*(trace+[0]*(224-len(trace))))+bytes(m.memory[0x60000+i]for i in range(SIZE));out=(ctypes.c_ubyte*OUT)();lib.root_frame_run((ctypes.c_ubyte*len(payload)).from_buffer_copy(payload),out);got=bytes(out)
 if got!=want:
  for name,b in(('actual',got),('expected',want),('input',payload)):(HERE/f'first_failure.{name}.bin').write_bytes(b)
  raise AssertionError(dict(case=index,entry=hex(entry),mode=mode,at=at,byte=next(i for i,(a,b)in enumerate(zip(got,want))if a!=b)))
 expected+=want;actual+=got;inputs+=payload;steps+=m.steps
for name,b in(('inputs',inputs),('expected',expected),('actual',actual)):(HERE/f'{name}.bin').write_bytes(b)
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',cases=len(cases),original_instructions=steps,compared_bytes=len(actual),source_pins=pins,fixture_sha256=sha(HERE/'inputs.bin'),scope=__doc__+' Full mapped bytes and ordered calls compared, including live metadata/list mutation. No actual event pump, renderer, resource release or complete UI is supplied by these fixtures.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
