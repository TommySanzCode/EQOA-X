"""Original1564e4 and real transition arithmetic vs canonical native owner.
Inherited Core, color writing and queue submission are recording services here.
Their real owners are independently integrated in the retained scene successor.
"""
from pathlib import Path
import ctypes,hashlib,importlib.util,itertools,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host';HOST.mkdir(exist_ok=True);sys.path.insert(0,str(BASE/'initial_composition_contract'))
def load(n,p):s=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
base=load('primitive_paint_machine',BASE/'initial_composition_contract/original_runner.py');source=load('primitive_paint_words',BASE/'background_widget_contract/source_tools.py');words,assembly,refs,_=source.listing()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
pins={str(p):sha(p)for p in(Path(__file__),HERE/'paint.cpp',HERE/'paint.hpp',HERE/'bridge.cpp',BASE/'background_widget_contract/source_tools.py',BASE/'initial_composition_contract/original_runner.py',BASE/'initial_composition_contract/source_tools.py',BASE/'focus_navigation_contract/original.py',BASE/'focus_navigation_contract/navigation_model.py',BASE/'focus_navigation_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py',source.ELF)}
for relative,h in refs.items():p=BASE/'background_widget_contract'/relative;assert sha(p)==h;pins[str(p)]=h
helper=load('primitive_paint_arithmetic',BASE/'button_visual_contract/source.py');_,helper_words,helper_pins,_=helper.listing();pins[str(BASE/'button_visual_contract/source.py')]=sha(BASE/'button_visual_contract/source.py')
for relative,h in helper_pins.items():p=(BASE/'button_visual_contract'/relative).resolve();assert sha(p)==h;pins[str(p)]=h
words.update({a:w for a,w in helper_words.items()if 0x170638<=a<0x170d44})
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
c=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',short(HERE/'paint.cpp'),short(HERE/'bridge.cpp'),'-o',str(HOST/'paint.dll')],env=env,capture_output=True,text=True);(HOST/'compile.log').write_text(c.stdout+c.stderr,encoding='utf-8',newline='\n')
if c.returncode:print(c.stdout+c.stderr)
c.check_returncode();dllpath=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HOST/'paint.dll'));lib.primitive_paint_run.argtypes=[ctypes.POINTER(ctypes.c_uint8)]*2;lib.primitive_paint_run.restype=ctypes.c_uint
OBJ=0x2100000;SIZE=0x908;OUT=16+SIZE+48;rng=random.Random(0x1564e4);cases=[]
for bank,selected,enabled,restart,active,current,mode in itertools.product((0,1),(0,0xffffffff),(0,1),(0,1),(0,1),(0,999,1000),range(5)):
 image=bytearray(rng.randbytes(SIZE));
 for at,v in((0x4ec,bank),(0x9c,selected),(0xa0,selected^restart),(0x5f8,enabled),(0x8a0,active)):struct.pack_into('<I',image,at,v)
 struct.pack_into('<4q',image,0x880,current,1000,10,current*65536//1000);cases.append(struct.pack('<4I',mode,1+len(cases)%2,0x14d5bc if len(cases)%2 else 0x700100,0)+image)
# Original inactive path must not inspect unused invalid descriptor fields.
image=bytearray(rng.randbytes(SIZE))
for at,v in((0xa0,0),(0x9c,0),(0x5f8,0),(0x8a0,0)):struct.pack_into('<I',image,at,v)
struct.pack_into('<4q',image,0x880,-1,0,0,-1);cases.append(struct.pack('<4I',0,0,0x14d5bc,0)+image)
program={a:w for a,w in words.items()if not(0x14d5bc<=a<0x14d678 or 0x1569f4<=a<0x156a58 or 0x171828<=a<0x171830)}
instructions=total=0;digest=hashlib.sha256();inputs=hashlib.sha256()
for index,payload in enumerate(cases):
 mode,at,parent,_=struct.unpack_from('<4I',payload);m=base.Machine();m.words=program;m.write(OBJ,payload[16:]);m.store(0x1c2924,4,parent);trace=[]
 def service(pc):
  assert pc in(0x14d5bc,0x700100,0x1569f4,0x171828),hex(pc)
  obj=m.r[4]&0xffffffff;trace.extend([pc,0x60000+(obj-OBJ),m.load(OBJ+0x8a0,4),m.load(OBJ+0x880,4)])
  if len(trace)//4!=at:return
  if mode==1:m.store(OBJ+0x5f8,4,0);m.store(OBJ+0x9c,4,0);m.store(OBJ+0x8a0,4,0)
  if mode==2:m.store(OBJ+0x5f8,4,1);m.store(OBJ+0x9c,4,1);m.store(OBJ+0x4ec,4,1)
  if mode==3:
   m.store(OBJ+0x8a0,4,1)
   for off,v in((0x880,7),(0x888,7),(0x890,3),(0x898,65536)):m.store(OBJ+off,8,v)
  if mode==4:m.store(OBJ+0x8a0,4,1);m.store(OBJ+0x898,8,32768);m.write(OBJ+0x8c0,b'\x11'*4);m.write(OBJ+0x8d0,b'\xe7'*4)
 m.api=service;_,steps=m.invoke(0x1564e4,OBJ);instructions+=steps;n=len(trace)//4;assert n<=3
 want=struct.pack('<4I',0,0,n,n)+m.bytes(OBJ,SIZE)+struct.pack('<12I',*(trace+[0]*(12-len(trace))))
 out=(ctypes.c_uint8*OUT)();lib.primitive_paint_run((ctypes.c_uint8*len(payload)).from_buffer_copy(payload),out);got=bytes(out)
 if got!=want:
  for name,b in(('actual',got),('expected',want),('input',payload)):(HOST/f'failure.{name}.bin').write_bytes(b)
  raise AssertionError(dict(case=index,mode=mode,at=at,byte=next(i for i,(a,b)in enumerate(zip(got,want))if a!=b)))
 total+=len(got);digest.update(got);inputs.update(payload)
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',cases=len(cases),original_instructions=instructions,compared_bytes=total,compared_sha256=digest.hexdigest(),inputs_sha256=inputs.hexdigest(),source_pins=pins,scope=__doc__+' Native descriptor domain current0..goal1..1000000,divisor1..1024,fraction0..65536; inactive descriptor remains uninspected. Source interpolates before advancement and clears active only on a later call observing endpoint. No device cadence/hardware/PS2 runtime claim.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
