"""Literal Label paint instructions vs native outer owner and controlled recording services.

Color delivery, inherited draw and text leaves are explicitly recording services
in this isolated check. Their production owners and target execution are separate.
"""
from pathlib import Path
import ctypes,hashlib,importlib.util,itertools,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host';HOST.mkdir(exist_ok=True);sys.path.insert(0,str(BASE/'initial_composition_contract'))
def load(n,p):s=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
base=load('paint_composition',BASE/'initial_composition_contract/original_runner.py');source=load('paint_label_words',BASE/'label_layout_lifecycle_contract/source.py');data,words,assembly,refs=source.listing()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
pins={str(p):sha(p)for p in(Path(__file__),HERE/'paint.cpp',HERE/'paint.hpp',HERE/'bridge.cpp',BASE/'label_layout_lifecycle_contract/source.py',BASE/'initial_composition_contract/original_runner.py',BASE/'initial_composition_contract/source_tools.py',BASE/'focus_navigation_contract/original.py',BASE/'focus_navigation_contract/navigation_model.py',BASE/'focus_navigation_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py')}
for relative,h in refs.items():p=BASE/'label_layout_lifecycle_contract'/relative;assert sha(p)==h;pins[str(p)]=h
elf=BASE.parents[2]/'extracted/NTGUI2.ELF';assert hashlib.sha256(data).hexdigest()==sha(elf);pins[str(elf)]=sha(elf)
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
c=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',short(HERE/'paint.cpp'),short(HERE/'bridge.cpp'),'-o',str(HOST/'paint.dll')],env=env,capture_output=True,text=True);(HOST/'compile.log').write_text(c.stdout+c.stderr,encoding='utf-8',newline='\n')
if c.returncode:print(c.stdout+c.stderr)
c.check_returncode();dllpath=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HOST/'paint.dll'));lib.label_paint_run.argtypes=[ctypes.POINTER(ctypes.c_uint8)]*2;lib.label_paint_run.restype=ctypes.c_uint
OBJ=0x2100000;SIZE=2528;OUT=2644;rng=random.Random(0x154590);cases=[]
for entry,opacity,flag,mode in itertools.product((0x154590,0x154660),(0,1,127,128,254,255,256,65535,0x7fffffff,0x80000000,0xffffffff),(0,1,0x80000000),range(5)):
 image=bytearray(rng.randbytes(SIZE));struct.pack_into('<I',image,0x618,opacity);struct.pack_into('<I',image,0x9d0,flag);at=1 if mode in(1,3)else(2 if entry==0x154590 else 1);cases.append(struct.pack('<5I',entry,mode,at,0x1564e4 if entry==0x154590 else 0x14d678,0)+image)
instructions=0;total=0;digest=hashlib.sha256();inputs=hashlib.sha256()
for index,payload in enumerate(cases):
 entry,mode,at,parent,_=struct.unpack_from('<5I',payload);m=base.Machine();m.words={a:w for a,w in words.items()if 0x154590<=a<0x154684};m.write(OBJ,payload[20:]);m.store(0x1c427c,4,parent);m.store(0x1c4280,4,parent);trace=[]
 def service(pc):
  assert pc in(0x1529ac,0x1564e4,0x14d678,0x700200,0x1546b4,0x154768),hex(pc)
  trace.extend([pc,0 if pc==0x1529ac else 0x60000,*struct.unpack('<4I',m.bytes(m.r[4]&0xffffffff,16))]if pc==0x1529ac else[pc,0x60000,0,0,0,0])
  if len(trace)//6!=at:return
  if mode==1:m.write(OBJ+0x9c0,b'\xe5'*16);m.store(OBJ+0x618,4,0xffffffff);m.store(0x1c427c,4,0x700200);m.store(0x1c4280,4,0x700200)
  if mode==2:m.store(OBJ+0x9d0,4,0 if m.load(OBJ+0x9d0,4)else 1)
  if mode==3:m.store(OBJ+0x924,4,0xdeadbeef);m.store(OBJ+0x928,4,0)
  if mode==4:m.store(OBJ+0x9d0,4,0x80000000)
 m.api=service;_,steps=m.invoke(entry,OBJ);instructions+=steps;n=len(trace)//6;want=struct.pack('<5I',0,0,n,n,m.load(0x1c427c,4))+m.bytes(OBJ,SIZE)+struct.pack('<24I',*(trace+[0]*(24-len(trace))))
 out=(ctypes.c_uint8*OUT)();lib.label_paint_run((ctypes.c_uint8*len(payload)).from_buffer_copy(payload),out);got=bytes(out)
 if got!=want:
  for name,b in(('actual',got),('expected',want),('input',payload)):(HOST/f'failure.{name}.bin').write_bytes(b)
  raise AssertionError(dict(case=index,entry=hex(entry),mode=mode,byte=next(i for i,(a,b)in enumerate(zip(got,want))if a!=b)))
 total+=len(got);digest.update(got);inputs.update(payload)
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',cases=len(cases),original_instructions=instructions,compared_bytes=total,compared_sha256=digest.hexdigest(),inputs_sha256=inputs.hexdigest(),source_pins=pins,scope=__doc__+' Signed low32 opacity product, signed division by255 and SB narrowing; live class reload after color callback, live truncation selector after inherited callback. No full text renderer or hardware/PS2 runtime claim.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
