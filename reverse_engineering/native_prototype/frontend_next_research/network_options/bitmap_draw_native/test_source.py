"""Original15dac4 outer order vs native with explicit recording/mutating services.
Upload/material, UV, inherited drawing and packet submission remain controlled
services in this isolated test, not implemented texture rendering.
"""
from pathlib import Path
import ctypes,hashlib,importlib.util,itertools,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host';HOST.mkdir(exist_ok=True);sys.path.insert(0,str(BASE/'initial_composition_contract'))
def load(n,p):s=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
base=load('bitmap_draw_machine',BASE/'initial_composition_contract/original_runner.py');source=load('bitmap_draw_words',BASE/'background_widget_contract/source_tools.py');words,assembly,refs,_=source.listing()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
pins={str(p):sha(p)for p in(Path(__file__),HERE/'draw.cpp',HERE/'draw.hpp',HERE/'bridge.cpp',BASE/'background_widget_contract/source_tools.py',BASE/'initial_composition_contract/original_runner.py',BASE/'initial_composition_contract/source_tools.py',BASE/'focus_navigation_contract/original.py',BASE/'focus_navigation_contract/navigation_model.py',BASE/'focus_navigation_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py',source.ELF)}
for relative,h in refs.items():p=BASE/'background_widget_contract'/relative;assert sha(p)==h;pins[str(p)]=h
def short(p):
 buf=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),buf,len(buf));assert 0<n<len(buf);return buf.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
c=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',short(HERE/'draw.cpp'),short(HERE/'bridge.cpp'),'-o',str(HOST/'draw.dll')],env=env,capture_output=True,text=True);(HOST/'compile.log').write_text(c.stdout+c.stderr,encoding='utf-8',newline='\n')
if c.returncode:print(c.stdout+c.stderr)
c.check_returncode();dllpath=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HOST/'draw.dll'));lib.bitmap_draw_run.argtypes=[ctypes.POINTER(ctypes.c_uint8)]*2;lib.bitmap_draw_run.restype=ctypes.c_uint
OBJ=0x2100000;SIZE=0xec0;OUT=20+SIZE+128;rng=random.Random(0x15dac4);cases=[]
for bank,pending,flags,fmt,mode in itertools.product((0,1),(0,1,2,0x80000000,0xffffffff),(0,1,2,0x1e,0x1f,0xffffffffffffffff,0xffffffff00000000,0x1000000000000001),(0,0x13),range(6)):
 image=bytearray(rng.randbytes(SIZE))
 for at,v in((0x4ec,bank),(0xea8,pending),(0xe84,fmt)):struct.pack_into('<I',image,at,v)
 struct.pack_into('<Q',image,0xeb0,flags);cases.append(struct.pack('<4I',mode,1+len(cases)%7,0x14d678 if len(cases)%2 else 0x700100,0)+image)
program={a:w for a,w in words.items()if 0x15dac4<=a<0x15dbbc};instructions=total=0;digest=hashlib.sha256();inputs=hashlib.sha256()
for index,payload in enumerate(cases):
 mode,at,parent,_=struct.unpack_from('<4I',payload);m=base.Machine();m.words=program;m.write(OBJ,payload[16:]);m.store(0x1c4280,4,parent);trace=[]
 def service(pc):
  assert pc in(0x15e030,0x15e110,0x15eaf4,0x14d678,0x700100,0x700200,0x171828),hex(pc)
  trace.extend([pc,0x60000+(m.r[4]&0xffffffff)-OBJ,m.load(OBJ+0xea8,4),m.load(OBJ+0xeb0,4)])
  if len(trace)//4!=at:return
  if mode==1:m.store(OBJ+0xea8,4,0);m.store(OBJ+0xeb0,8,0)
  if mode==2:m.store(OBJ+0xeb0,8,1)
  if mode==3:m.store(OBJ+0x4ec,4,m.load(OBJ+0x4ec,4)^1);m.store(OBJ+0xe84,4,0x13)
  if mode==4:m.store(0x1c4280,4,0x700200);m.store(OBJ+0x4ec,4,1)
  if mode==5:m.store(OBJ+0xeb0,8,0xffff000000000001);m.store(OBJ+0xea8,4,1)
 m.api=service;_,steps=m.invoke(0x15dac4,OBJ);instructions+=steps;n=len(trace)//4;assert n<=8
 want=struct.pack('<5I',0,0,n,n,m.load(0x1c4280,4))+m.bytes(OBJ,SIZE)+struct.pack('<32I',*(trace+[0]*(32-len(trace))))
 out=(ctypes.c_uint8*OUT)();lib.bitmap_draw_run((ctypes.c_uint8*len(payload)).from_buffer_copy(payload),out);got=bytes(out)
 if got!=want:
  for name,data in(('actual',got),('expected',want),('input',payload)):(HOST/f'failure.{name}.bin').write_bytes(data)
  raise AssertionError(dict(case=index,mode=mode,at=at,byte=next(i for i,(a,b)in enumerate(zip(got,want))if a!=b)))
 total+=len(got);digest.update(got);inputs.update(payload)
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',cases=len(cases),original_instructions=instructions,compared_bytes=total,compared_sha256=digest.hexdigest(),inputs_sha256=inputs.hexdigest(),source_pins=pins,scope=__doc__+' Full64-bit flag preservation/zeroing, wrapped live pending decrement, class reload after uploads, format reload after first packet and fresh bank for each packet. No actual upload/glyph/GPU/hardware/PS2 runtime claim.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
