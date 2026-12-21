"""Full original Core/Composite dirty packet updates with explicit position services."""
from pathlib import Path
import csv,ctypes,hashlib,importlib.util,itertools,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def load(name,path):s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
elf=load('updates_elf',BASE/'initial_input_contract/source_pin.py');integer=load('updates_integer',BASE/'initial_input_contract/original_integer.py');raw=elf.original();words={};pins={}
ENTRIES=(0x14d6f0,0x14de58,0x14dea4,0x14decc,0x14df1c,0x14e008,0x14e038,0x14e0e4,0x14e15c,0x14fddc,0x150634,0x15065c,0x1506bc)
for relative in('hit_dispatch_contract/export_03','hit_dispatch_contract/export_04','inherited_context_contract/export_02','background_raster_native/export_03'):
 folder=BASE/relative;entries={int(r['address'],16)for r in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t')};active=False
 for r in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
  pc=int(r['address'],16)
  if pc in entries:active=pc in ENTRIES
  if active:b=bytes.fromhex(r['bytes']);assert len(b)==4 and b==elf.raw(raw,pc,4);words[pc]=int.from_bytes(b,'little')
 for name in('instructions.tsv','functions.tsv','decompiled.c'):p=folder/name;pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
assert all(e in words for e in ENTRIES)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
for p in(Path(__file__),HERE/'update.cpp',HERE/'update.hpp',HERE/'bridge.cpp',elf.ELF,BASE/'initial_input_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py'):pins[str(p)]=sha(p)
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',short(HERE/'update.cpp'),short(HERE/'bridge.cpp'),'-o',str(HERE/'host.dll')],env=env,capture_output=True,text=True);(HERE/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();dll_directory=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HERE/'host.dll'));lib.update_run.argtypes=[ctypes.POINTER(ctypes.c_ubyte)]*2;lib.update_run.restype=ctypes.c_uint
SIZE=0x870;OUT=344+SIZE;rng=random.Random(0x14d6f0);cases=[]
for entry,bank,mode,variant in itertools.product(ENTRIES,(0,1),range(5),range(6)):
 b=bytearray(rng.randbytes(SIZE));put=lambda at,v:struct.pack_into('<I',b,at,v&0xffffffff)
 put(0x4ec,bank);put(0,0x68000);put(8,variant&1);put(0x858,(variant//2)&1);put(0x98,(0,1,2,0xffffffff,0x80000000,7)[variant]);put(0x618,(0,1,127,255,0x7fffffff,0xffffffff)[variant]);width,height=((640,448),(0,0),(800,600),(0xffffffff,0x80000000),(2048,2048),(0x12345678,0x87654321))[variant]
 inherited=0x700100 if variant==5 else 0x14d6f0
 cases.append(struct.pack('<4I',entry,mode,1,inherited)+b+struct.pack('<2I',width,height))
m=integer.Machine(words);expected=bytearray();actual=bytearray();inputs=bytearray();steps=0
for index,payload in enumerate(cases):
 entry,mode,at,inherited=struct.unpack_from('<4I',payload);b=payload[16:16+SIZE];m.memory={};m.r=[0]*32;m.steps=0;m.hi=m.lo=0
 for i,v in enumerate(b):m.memory[0x60000+i]=v
 m.store(0x1c2930,4,inherited);m.store(0x502f10,8,int.from_bytes(payload[-8:],'little'));trace=[]
 def service(pc):
  assert pc in(0x14cba8,0x700100),hex(pc);count=2 if pc==0x14cba8 else 0;obj=m.r[4]&0xffffffff;args=[m.r[5]&0xffffffff,m.r[6]&0xffffffff]if count else[0,0];trace.extend((pc,obj,count,*args));n=len(trace)//5
  if n==at:
   if mode==1:m.store(0x604ec,4,m.load(0x604ec,4)^1);m.store(0x605dc,4,1)
   elif mode==2:
    m.store(0x502f10,4,800);m.store(0x502f14,4,600)
    for off,v in((0x828,0xffff0123),(0x82c,0x8000fabc),(0x834,0xffffffe0)):m.store(0x60000+off,4,v)
   elif mode==3:
    for off,v in((0x618,0x87654321),(0x5c0,0xaabbccdd),(0x5a0,0x80000000)):m.store(0x60000+off,4,v)
   elif mode==4:m.store(0x60858,4,0);m.store(0x60098,4,0x12345678)
 m.api=service;m.invoke(entry,0x60000);want=struct.pack('<6I',0,0,len(trace)//5,len(trace)//5,m.load(0x502f10,4),m.load(0x502f14,4))+struct.pack('<80I',*(trace+[0]*(80-len(trace))))+bytes(m.memory[0x60000+i]for i in range(SIZE))
 out=(ctypes.c_ubyte*OUT)();lib.update_run((ctypes.c_ubyte*len(payload)).from_buffer_copy(payload),out);got=bytes(out)
 if got!=want:
  for name,data in(('actual',got),('expected',want),('input',payload)):(HERE/f'first_failure.{name}.bin').write_bytes(data)
  raise AssertionError(dict(case=index,entry=hex(entry),bank=b[0x4ec],mode=mode,byte=next(i for i,(a,b)in enumerate(zip(got,want))if a!=b)))
 inputs+=payload;expected+=want;actual+=got;steps+=m.steps
for name,b in(('inputs',inputs),('expected',expected),('actual',actual)):(HERE/f'{name}.bin').write_bytes(b)
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',cases=len(cases),original_instructions=steps,compared_bytes=len(actual),source_pins=pins,fixture_sha256=sha(HERE/'inputs.bin'),scope=__doc__+' Entire image, display and ordered callbacks compared; graphics submission/drawing and full UI integration remain absent.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
