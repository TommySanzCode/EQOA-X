"""Execute original Core/Button event words against native canonical-image state and ordered services."""
from pathlib import Path
import csv,ctypes,hashlib,importlib.util,itertools,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def load(name,path):
 s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
elf=load('core_event_elf',BASE/'initial_input_contract/source_pin.py');integer=load('core_event_integer',BASE/'initial_input_contract/original_integer.py');raw=elf.original();words={};pins={}
for relative in('initial_input_contract/export_03','initial_input_contract/export_04'):
 folder=BASE/relative;entries={int(r['address'],16)for r in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t')};active=False
 for r in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
  pc=int(r['address'],16)
  if pc in entries:active=pc in(0x14e434,0x162960,0x16f854)
  if active:
   b=bytes.fromhex(r['bytes']);assert len(b)==4 and b==elf.raw(raw,pc,4);words[pc]=int.from_bytes(b,'little')
 for name in('instructions.tsv','functions.tsv','decompiled.c'):p=folder/name;pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
assert all(e in words for e in(0x14e434,0x162960,0x16f854))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
for p in(Path(__file__),HERE/'events.cpp',HERE/'events.hpp',HERE/'bridge.cpp',BASE/'live_geometry_native/geometry.hpp',BASE/'initial_input_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py',elf.ELF):pins[str(p)]=sha(p)
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',short(HERE/'events.cpp'),short(HERE/'bridge.cpp'),'-o',str(HERE/'host.dll')],env=env,capture_output=True,text=True);(HERE/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();dll_directory=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HERE/'host.dll'));lib.core_events_run.argtypes=[ctypes.POINTER(ctypes.c_ubyte)]*2;lib.core_events_run.restype=ctypes.c_uint
SIZE=0x1000;OUT=SIZE+1056;rng=random.Random(0x14e434);cases=[]
def fixture(entry,typ,variant=0,mode=0,at=0,event=0x980,parent=0x14e434,hit=1):
 b=bytearray(rng.randbytes(SIZE))
 def put(off,value):struct.pack_into('<I',b,off,value&0xffffffff)
 for off,value in((0x4c,0x68000),(0xc8,0),(0x560,0),(0x600,0),(0x608,0),(0x60c,1)):put(off,value)
 for off in(0x588,0x58c,0x590,0x594,0x598,0x59c):put(off,0x71000+off if variant&1 else 0)
 if variant&2:put(0xc8,0x80000111);put(0x560,0x80000222)
 if variant&4:put(0x600,0xffffffff);put(0x608,0x80000000);put(0x60c,0xffffffff);put(0x564,0x80000000)
 put(event,typ|0x55aa0000);put(event+0x14,0x80000000);put(event+0x18,0x7fffffff);put(event+0x20,0xffffffff)
 return struct.pack('<8I2Q',entry,mode,at,parent,hit&0xffffffff,hit>>32,event,variant,0xffffffff80000001,0x100000002)+b
for entry,typ,variant,hit in itertools.product((0x14e434,0x162960),range(14),range(8),(0,1,0x100000000)):
 cases.append(fixture(entry,typ,variant,hit=hit))
for entry,typ,mode,at in itertools.product((0x14e434,0x162960),range(1,12),range(1,8),range(1,9)):
 cases.append(fixture(entry,typ,7,mode,at))
for entry,typ,event in itertools.product((0x14e434,0x162960),range(1,12),(0x4dc,0x4e0,0x4f0)):
 cases.append(fixture(entry,typ,7,event=event))
for typ,mode,at,hit in itertools.product(range(14),range(8),(1,2),(0,1,0x100000000,0x87654321fedcba98)):
 cases.append(fixture(0x162960,typ,7,mode,at,parent=0x700130,hit=hit))
# Unsigned remainder is proven by divu at14e5ac; the decompiler's signed '%' is not authority.
for count,divisor in itertools.product((0,1,0x7fffffff,0x80000000,0xfffffffe,0xffffffff),(1,2,3,0x7fffffff,0x80000000,0xffffffff)):
 p=bytearray(fixture(0x162960,5,7));struct.pack_into('<I',p,48+0x564,count);struct.pack_into('<I',p,48+0x60c,divisor);cases.append(bytes(p))
completed_cases=len(cases)
for entry in(0x14e434,0x162960):
 p=bytearray(fixture(entry,5,7));struct.pack_into('<I',p,48+0x60c,0);cases.append(bytes(p))
m=integer.Machine(words);expected=bytearray();actual=bytearray();inputs=bytearray();steps=0
for index,payload in enumerate(cases):
 entry,mode,at,parent,lo,hi,event,variant,tx,ty=struct.unpack_from('<8I2Q',payload);m.memory={};m.r=[0]*32;m.steps=0;m.hi=m.lo=0
 for i,v in enumerate(payload[48:]):m.memory[0x60000+i]=v
 m.store(0x1c42c4,4,parent);m.store(0x680d8,4,0x700110)
 for i,v in enumerate(elf.raw(raw,0x4fcc70,44)):m.memory[0x4fcc70+i]=v
 trace=[]
 def service(pc):
  count={0x14cfe4:0,0x14efd0:1,0x14ef48:3,0x700110:4,0x700120:4,0x700130:3}.get(pc);obj=m.r[4];args=[];result=0
  if pc==0x151524:
   code=m.load(m.r[6],4);known={6:3,7:4,8:4,10:4,11:4,12:1}[code];args=[m.r[5]&0xffffffff]+[m.load(m.r[6]+i*4,4)for i in range(known)];count=known+1;obj=m.r[4]&0xffffffff
  else:
   assert count is not None,hex(pc);args=m.r[5:5+count]
   result=0x62000 if pc==0x14cfe4 else 0x70000+len(trace)*0x20 if pc==0x14ef48 else (lo|(hi<<32))if pc in(0x700110,0x700120,0x700130)else 0
  trace.append(struct.pack('<IQI6Q',pc,obj,count,*(args+[0]*(5-len(args))),result));n=len(trace)
  if n==at:
   def put(off,v):m.store(0x60000+off,4,v)
   if mode==1:put(event,0xa5a50009);put(event+0x14,0x80000000);put(event+0x18,0x7fffffff)
   elif mode==2:put(0xc8,0x87654321);put(0x560,0xfedcba98);put(0x600,0x80000001);put(0x608,0xffffffff)
   elif mode==3:put(0x5a0,0x80000000);put(0x5a4,0x7fffffff);put(0x59c,0x76543210)
   elif mode==4:
    for off in(0x588,0x58c,0x590,0x594,0x598,0x59c):put(off,0)
   elif mode==5:m.store(0x680d8,4,0x700120);put(event,0xffff0005);put(0x564,0xffffffff);put(0x60c,0x80000000)
   elif mode==6:put(0x4ec,m.load(0x604ec,4)^1);put(0x588,0x12345678);put(event+0x20,0xffffffff)
   elif mode==7:put(event,0x80000000)
  m.r[2]=result
 trap=index>=completed_cases;m.stops={0x14e5ac}if trap else set();m.api=service;m.invoke(entry,0x60000,0x60000+event,tx,ty)
 if trap:assert words[0x14e5b4]==0x1cd and m.load(0x6060c,4)==0
 value=0x123456789abcdef0 if trap else m.r[2]
 want=struct.pack('<8I',7 if trap else 0,0x14e5b4 if trap else 0,len(trace),len(trace),value&0xffffffff,value>>32,m.load(0x1c42c4,4),m.load(0x680d8,4))+b''.join(trace)+bytes(1024-len(trace)*64)+bytes(m.memory[0x60000+i]for i in range(SIZE))
 out=(ctypes.c_ubyte*OUT)();lib.core_events_run((ctypes.c_ubyte*len(payload)).from_buffer_copy(payload),out);got=bytes(out)
 if got!=want:
  for name,b in(('actual',got),('expected',want),('input',payload)):(HERE/f'first_failure.{name}.bin').write_bytes(b)
  raise AssertionError(dict(case=index,entry=hex(entry),type=m.load(0x60000+event,2),mode=mode,at=at,byte=next(i for i,(a,b)in enumerate(zip(got,want))if a!=b)))
 expected+=want;actual+=got;inputs+=payload;steps+=m.steps
for name,b in(('inputs',inputs),('expected',expected),('actual',actual)):(HERE/f'{name}.bin').write_bytes(b)
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',cases=len(cases),completed_original_cases=completed_cases,original_trap_prefixes=len(cases)-completed_cases,original_instructions=steps,compared_bytes=len(actual),source_pins=pins,fixture_sha256=sha(HERE/'inputs.bin'),scope=__doc__+' Full mapped image, live method words,64-bit returns/arguments and known callback payloads compared. Two zero-divisor cases compare the original prefix before divu and verify the original break7 instruction; native reports that boundary, not successful completion. Services are controlled fixtures, not actual timers/callback owner, hierarchy, input device, renderer or complete UI.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
