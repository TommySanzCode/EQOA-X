"""Execute original frame/visibility/tree words; virtual painters remain declared services."""
from pathlib import Path
import ctypes,hashlib,importlib.util,itertools,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def load(name,path):s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
elf=load('frame_elf',BASE/'initial_input_contract/source_pin.py');integer=load('frame_integer',BASE/'initial_input_contract/original_integer.py')
raw=elf.original();report=json.loads((BASE/'inherited_context_contract/source_evidence.json').read_text());words={};pins={}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
for entry in(0x14c778,0x14c900,0x150054,0x14b164):
 row=next(r for r in report['ranges']if r['address']==entry);p=Path(row['binary']);b=p.read_bytes();assert sha(p)==row['sha256']and b==elf.raw(raw,entry,len(b));pins[str(p)]=sha(p);words.update(zip(range(entry,entry+len(b),4),struct.unpack('<'+'I'*(len(b)//4),b)))
for entry in(0x137320,0x14cf88,0x14cfb8):words.update(elf.program((entry,)))
for p in(Path(__file__),HERE/'frame.cpp',HERE/'frame.hpp',HERE/'bridge.cpp',BASE/'live_geometry_native/geometry.hpp',elf.ELF,BASE/'initial_input_contract/source_pin.py',BASE/'initial_input_contract/source_evidence.json',BASE/'initial_input_contract/original_integer.py',BASE/'inherited_context_contract/source_evidence.json'):pins[str(p)]=sha(p)
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',short(HERE/'frame.cpp'),short(HERE/'bridge.cpp'),'-o',str(HERE/'host.dll')],env=env,capture_output=True,text=True);(HERE/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8');r.check_returncode()
dll_directory=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HERE/'host.dll'));lib.frame_run.argtypes=[ctypes.POINTER(ctypes.c_uint32)]*2;lib.frame_run.restype=ctypes.c_uint
START=0x60000;SIZE=0x6000;N=SIZE//4;OUT=7+N+256*5;INPUT=9+N
def fixture(entry,mode=0,at=0):
 row=[entry,START,0,0,mode,at]+[0]*(N+3)
 def put(a,v):row[6+(a-START)//4]=v&0xffffffff
 for obj,table in((START,0x64000),(0x61000,0x64200),(0x62000,0x64400),(0x63000,0x64600)):
  for off,v in((0x4c,table),(0xa4,1),(0xa8,1),(0x98,1),(0x538,1)):put(obj+off,v)
 for table,i in((0x64000,0),(0x64200,1),(0x64400,2),(0x64600,3)):
  for off,v in((0x74,0x700010+i*0x1000),(0x80,0x700020+i*0x1000),(0x10c,0x700030+i*0x1000),(0x118,0x700040+i*0x1000)):put(table+off,v)
 put(START+0x854,2);put(START+0x848,0x65000)
 for node,child,next_ in((0x65000,0x61000,0x65020),(0x65020,0x62000,START+0x840)):
  put(node,1);put(node+16,child);put(node+8,next_)
 row[-3:]=[0x64200,0,START]
 return row,put
cases=[]
for deleting,defer,already in itertools.product((0,1,7),(0,1,2),(0,1,0xffffffff)):
 row,p=fixture(0x14c778);p(START+0xac,deleting);p(START+0xb4,defer);p(START+0xb0,already);cases.append(row)
for dirty,maintenance,before,draw,enabled in itertools.product((0,1,2),(0,1),(0,1),(0,1),(0,1)):
 row,p=fixture(0x14c778);p(START+0x98,dirty);p(0x64000+0x118,0x700040 if maintenance else 0);p(0x64000+0x10c,0x700030 if before else 0);p(0x64000+0x74,0x700010 if draw else 0);p(START+0x538,enabled);cases.append(row)
for bank,field,active,shown,onscreen,kind in itertools.product((0,1),(0,1),(0,1),(0,1),(0,1),range(4)):
 row,p=fixture(0x150054);p(START+0x4ec,bank);row[-2]=field;p(0x65000,active);p(0x61000+0xa4,shown);p(0x61000+0xa8,onscreen)
 if kind==1:p(0x64200,0x64600);row[-3]=0x64600
 if kind==2:p(0x64200+0x6c,1)
 if kind==3:p(0x64200+0x70,1)
 cases.append(row)
for entry in(0x137320,0x14cf88,0x14cfb8):
 for current,value in itertools.product((0,1,7),(0,1,0x100000000,0xffffffffffffffff)):
  row,p=fixture(entry);p(START+0xa4,current);row[2:4]=[value&0xffffffff,value>>32];cases.append(row)
for mode,at,entry in itertools.product(range(1,6),range(1,9),(0x14c778,0x150054)):
 row,p=fixture(entry,mode,at);cases.append(row)
# Nested frame tree dispatch occurs inside an explicitly declared virtual draw.
for bank,field in itertools.product((0,1),(0,1)):
 row,p=fixture(0x14c778);p(0x64000+0x74,0x700100);p(START+0x4ec,bank);row[-2]=field;cases.append(row)
machine=integer.Machine(words);instructions=0;visited=set();original_actual=bytearray();native_actual=bytearray();all_inputs=bytearray()
# Observe executed instruction addresses without changing arithmetic semantics.
original_plain=machine.plain
def plain(word):visited.add(machine.pc);original_plain(word)
machine.plain=plain
for i,row in enumerate(cases):
 m=machine;m.memory={};m.r=[0]*32;m.steps=0;m.hi=m.lo=0;m.stops=set();trace=[]
 for j,v in enumerate(row[6:6+N]):m.store(START+j*4,4,v)
 for a,v in zip((0x502ee8,0x502f28,0x10c7508),row[-3:]):m.store(a,4,v)
 def service(pc):
  obj=m.r[4]&0xffffffff;n=1 if pc==0x14b628 else 0;value=m.r[5]if n else 0;trace.extend((pc,obj,n,value&0xffffffff,value>>32));index=len(trace)//5
  assert index<=256
  if index==row[5]:
   if row[4]==1:m.store(START+0x4c,4,0x64600);m.store(START+0x98,4,1)
   elif row[4]==2:m.store(0x65010,4,0x63000);m.store(0x65008,4,START+0x840)
   elif row[4]==3:m.store(0x502f28,4,m.load(0x502f28,4)^1);m.store(START+0x4ec,4,m.load(START+0x4ec,4)^1);m.store(START+0x854,4,0)
   elif row[4]==4:m.store(START+0x4c,4,0x64600);m.store(START+0xac,4,1)
   elif row[4]==5:m.store(0x65008,4,0x65020);m.store(0x61000+0xa4,4,0);m.store(0x62000+0xa4,4,1)
  if pc==0x700100:
   stop=m.r[31]&0xffffffff;m.stops.add(stop);m.run(0x150054);m.stops.remove(stop)
 m.api=service;m.invoke(row[0],row[2]|row[3]<<32)if row[0]==0x137320 else m.invoke(row[0],row[1])
 values=[0,0,len(trace)//5,len(trace)//5]+[m.load(START+j*4,4)for j in range(N)]+[m.load(a,4)for a in(0x502ee8,0x502f28,0x10c7508)]+trace+[0]*(1280-len(trace))
 want=struct.pack('<'+'I'*OUT,*values);out=(ctypes.c_uint32*OUT)();lib.frame_run((ctypes.c_uint32*INPUT)(*row),out);got=bytes(out)
 if got!=want:
  for name,b in(('actual',got),('expected',want),('input',struct.pack('<'+'I'*INPUT,*row))):(HERE/f'first_failure.{name}.bin').write_bytes(b)
  raise AssertionError(dict(case=i,entry=hex(row[0]),mode=row[4],at=row[5],word=next(j for j in range(OUT)if got[j*4:j*4+4]!=want[j*4:j*4+4])))
 instructions+=m.steps;original_actual+=want;native_actual+=got;all_inputs+=struct.pack('<'+'I'*INPUT,*row)
for name,b in(('actual',native_actual),('expected',original_actual),('inputs',all_inputs)):(HERE/f'{name}.bin').write_bytes(b)
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',cases=len(cases),original_instructions=instructions,compared_bytes=len(native_actual),source_pins=pins,fixture_sha256=sha(HERE/'inputs.bin'),scope=__doc__+' Captured services can change live classes/list links/eligibility/context. No real renderer, full frame loop, hardware or PS2 runtime claim.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
