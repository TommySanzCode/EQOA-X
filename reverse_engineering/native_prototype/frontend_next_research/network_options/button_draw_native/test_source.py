"""Actual Button1621bc with initialized live parent and canonical callback changes.

Inherited drawing,14c778 child frames and14c93c property calls are explicit
recording services in this isolated comparison, not successful product owners.
Compare complete object bytes and ordered, normalized property/service records.
"""
from pathlib import Path
import ctypes,hashlib,importlib.util,itertools,json,os,random,struct,subprocess,sys
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;VISUAL=BASE/'button_visual_contract'
sys.dont_write_bytecode=True;sys.path.insert(0,str(VISUAL))
spec=importlib.util.spec_from_file_location('button_draw_original',VISUAL/'original.py');original=importlib.util.module_from_spec(spec);spec.loader.exec_module(original)

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
pins={str(p):sha(p)for p in(Path(__file__),HERE/'draw.cpp',HERE/'draw.hpp',HERE/'bridge.cpp',VISUAL/'original.py',VISUAL/'source.py',BASE/'initial_composition_contract/original_runner.py',BASE/'focus_navigation_contract/original.py',BASE/'focus_navigation_contract/source_pin.py')}
data,words,source_pins,_=original.listing()
for name,h in source_pins.items():p=(VISUAL/name).resolve();assert sha(p)==h;pins[str(p)]=h
elf=BASE.parents[2]/'extracted/NTGUI2.ELF';assert elf.exists();pins[str(elf)]=sha(elf)

def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',short(HERE/'draw.cpp'),short(HERE/'bridge.cpp'),'-o',str(HERE/'host.dll')],env=env,capture_output=True,text=True);(HERE/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();dll_directory=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HERE/'host.dll'));lib.button_draw_run.argtypes=[ctypes.POINTER(ctypes.c_uint8)]*2;lib.button_draw_run.restype=ctypes.c_uint
SIZE=0xa30;ROW=25;OUT=20+SIZE+8*ROW*4;rng=random.Random(0x1621bc);cases=[]
def fixture(selected,active,current,goal=1000,divisor=8,fraction=0):
 b=bytearray(rng.randbytes(SIZE))
 for at,v in((0x910,0x61000),(0x914,0x62000),(0x91c,selected),(0x920,active)):struct.pack_into('<I',b,at,v&0xffffffff)
 struct.pack_into('<4q',b,0x928,current,goal,divisor,fraction);return b
for selected,active,mode,at in itertools.product((0,1,0xffffffff,0x80000000),(0,1),range(5),range(1,6)):
 b=fixture(selected,active,125);cases.append(struct.pack('<3I',mode,at,0x14d678 if at%2 else 0x700100)+b)
for i in range(192):
 goal=rng.choice((1,7,1000,1000000));current=rng.randrange(goal+1);b=fixture(i%2,1,current,goal,rng.choice((1,3,8,1024)),rng.randrange(65537))
 for at,v in((0x970,rng.choice((0,1,0x7fffffff,0x80000000,0xffffffff))),(0x9b0,rng.choice((0,1,0x7fffffff,0x80000000,0xffffffff)))):struct.pack_into('<I',b,at,v)
 cases.append(struct.pack('<3I',i%5,1+i%5,0x14d678)+b)
for active in(0,1):
 b=fixture(1,active,1000);cases.append(struct.pack('<3I',0,1,0x14d678)+b)
b=fixture(1,0,-1,-1,0,-1);cases.append(struct.pack('<3I',0,1,0x14d678)+b)
# Exercise every actual advancement through endpoint and inactive completion.
for selected in(0,1):
 current=fraction=0;active=1
 for i in range(44):
  b=fixture(selected,active,current,1000,8,fraction);cases.append(struct.pack('<3I',0,1,0x14d678)+b)
  if active:
   if current==1000:active=0
   else:current+=(1000-current+7)//8;fraction=current*65536//1000
instructions=0;inputs=bytearray();expected=bytearray();actual=bytearray()
for index,payload in enumerate(cases):
 mode,at,parent=struct.unpack_from('<3I',payload);image=payload[12:];m=original.Machine();m.write(original.OBJ,image);m.store(0x1c4280,4,parent);trace=[]
 def service(pc):
  assert pc in(0x14d678,0x700100,0x700200,0x14c93c,0x14c778),hex(pc)
  row=[pc,m.r[4]&0xffffffff,0]
  if pc==0x14c93c:
   row[2]=n=m.r[6];assert n in(1,3)
   for key,value in m.props(m.r[5],n):
    row.append(key)
    if key in(0x12,0x39,0xc8):row.extend(struct.unpack('<4I',m.bytes(value,16)))
    else:row.extend((value&0xffffffff,(value>>32)&0xffffffff))
  assert len(row)<=ROW;trace.extend(row+[0]*(ROW-len(row)))
  if len(trace)//ROW==at:
   if mode==1:m.store(original.OBJ+0x91c,4,0);m.store(original.OBJ+0x920,4,0);m.write(original.OBJ+0x928,b'\x5a'*32)
   elif mode==2:m.store(original.OBJ+0x910,4,0x64000);m.store(original.OBJ+0x914,4,0x63000)
   elif mode==3:m.store(0x1c4280,4,0x700200);m.store(original.OBJ+0x914,4,0x65000)
   elif mode==4:m.write(original.OBJ+0x950,b'\xe5'*0x80);m.store(original.OBJ+0x91c,4,0xffffffff)
 m.api=service;_,steps=m.invoke(0x1621bc,original.OBJ);instructions+=steps
 # Normalize owned object ID only; child IDs and inherited method stay live.
 for i in range(0,len(trace),ROW):
  if trace[i+1]==original.OBJ:trace[i+1]=0x60000
 count=len(trace)//ROW;want=struct.pack('<5I',0,0,count,count,m.load(0x1c4280,4))+m.bytes(original.OBJ,SIZE)+struct.pack('<200I',*(trace+[0]*(200-len(trace))))
 out=(ctypes.c_uint8*OUT)();lib.button_draw_run((ctypes.c_uint8*len(payload)).from_buffer_copy(payload),out);got=bytes(out)
 if got!=want:
  for name,b in(('actual',got),('expected',want),('input',payload)):(HERE/f'first_failure.{name}.bin').write_bytes(b)
  raise AssertionError(dict(case=index,mode=mode,at=at,byte=next(i for i,(a,b)in enumerate(zip(got,want))if a!=b)))
 inputs+=payload;expected+=want;actual+=got
for n,b in(('inputs',inputs),('expected',expected),('actual',actual)):(HERE/f'{n}.bin').write_bytes(b)
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',cases=len(cases),original_instructions=instructions,compared_bytes=len(actual),source_pins=pins,input_sha256=sha(HERE/'inputs.bin'),scope=__doc__+' Parent initialized14d678/overrides are explicit isolated services; no hardware runtime or complete drawing claim.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
