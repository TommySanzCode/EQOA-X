"""Original Primitive/Button dirty updates and real ordered service boundaries.

Inherited Core and child setters are controlled services in this isolated
comparison; actual retained integration must execute their real implementations.
"""
from pathlib import Path
import csv,ctypes,hashlib,importlib.util,itertools,json,os,random,struct,subprocess
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def load(n,p):s=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
elf=load('primitive_updates_elf',BASE/'initial_input_contract/source_pin.py');integer=load('primitive_updates_integer',BASE/'initial_input_contract/original_integer.py');raw=elf.original()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
ENTRIES=(0x1565f4,0x1569e0,0x1569f4,0x156a58,0x1623b8,0x1629fc,0x162a50);words={};pins={}
for relative in('background_widget_contract/export_04','inherited_context_contract/export_05','button_visual_contract/export_01'):
 folder=BASE/relative;entries={int(r['address'],16)for r in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t')};active=False
 for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
  pc=int(row['address'],16)
  if pc in entries:active=pc in ENTRIES
  if active:b=bytes.fromhex(row['bytes']);assert b==elf.raw(raw,pc,4);words[pc]=int.from_bytes(b,'little')
 for n in('functions.tsv','instructions.tsv','decompiled.c'):p=folder/n;pins[str(p)]=sha(p)
assert all(e in words for e in ENTRIES)
for p in(Path(__file__),HERE/'update.cpp',HERE/'update.hpp',HERE/'bridge.cpp',elf.ELF,BASE/'initial_input_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py'):pins[str(p)]=sha(p)
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',short(HERE/'update.cpp'),short(HERE/'bridge.cpp'),'-o',str(HERE/'host.dll')],env=env,capture_output=True,text=True);(HERE/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();dll_directory=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HERE/'host.dll'));lib.primitive_update_run.argtypes=[ctypes.POINTER(ctypes.c_uint8)]*2;lib.primitive_update_run.restype=ctypes.c_uint
SIZE=0xa30;OUT=24+SIZE+32*28;rng=random.Random(0x1565f4);cases=[]
for entry,bank,mode,variant in itertools.product(ENTRIES,(0,1),range(6),range(6)):
 b=bytearray(rng.randbytes(SIZE));put=lambda at,v:struct.pack_into('<I',b,at,v&0xffffffff)
 for at,v in((0x4ec,bank),(0x910,0x61000),(0x914,0x62000),(0x618,(0,1,128,255,0x80000000,0xffffffff)[variant])):put(at,v)
 core=0x700100 if variant==5 else 0x14d6f0;primitive=0x700200 if variant==4 else 0x1565f4
 cases.append(struct.pack('<5I',entry,mode,1,core,primitive)+b)
for i in range(256):
 b=bytearray(rng.randbytes(SIZE))
 for at,v in((0x4ec,i%2),(0x910,0x61000),(0x914,0x62000)):struct.pack_into('<I',b,at,v)
 cases.append(struct.pack('<5I',ENTRIES[i%7],i%6,1+i%5,0x14d6f0,0x1565f4)+b)
instructions=0;inputs=bytearray();expected=bytearray();actual=bytearray()
for index,payload in enumerate(cases):
 entry,mode,at,core,primitive=struct.unpack_from('<5I',payload);image=payload[20:];m=integer.Machine(words)
 for i,v in enumerate(image):m.memory[0x60000+i]=v
 m.store(0x1c2930,4,core);m.store(0x1c4288,4,primitive);trace=[]
 def service(pc):
  assert pc in(0x14d6f0,0x700100,0x700200,0x14cba8,0x14cc54),hex(pc)
  n=2 if pc in(0x14cba8,0x14cc54)else 0;row=[pc,m.r[4]&0xffffffff,n]
  for v in m.r[5:5+n]:row.extend((v&0xffffffff,v>>32))
  trace.extend(row+[0]*(7-len(row)));count=len(trace)//7
  if count==at:
   if mode==1:m.store(0x604ec,4,m.load(0x604ec,4)^1);m.store(0x608b0,4,0x7f123456)
   elif mode==2:
    for off,v in((0x5a0,0x80000001),(0x5a4,0xffffffff),(0x5d4,0xfedcba98),(0x5ac,0x87654321),(0x5b0,0x76543210)):m.store(0x60000+off,4,v)
   elif mode==3:
    for off,v in((0x914,0x63000),(0x910,0x64000),(0x5a0,0x12345678),(0x5a4,0x87654321)):m.store(0x60000+off,4,v)
   elif mode==4:
    for off,v in((0x618,0x87654321),(0x8b0,0xffeeddcc),(0x8d4,0x80000000)):m.store(0x60000+off,4,v)
   elif mode==5:m.store(0x1c2930,4,0x700100);m.store(0x1c4288,4,0x700200);m.store(0x605ac,4,0xffffffff);m.store(0x605b0,4,0x80000000)
 m.api=service;m.invoke(entry,0x60000);instructions+=m.steps
 count=len(trace)//7;want=struct.pack('<6I',0,0,count,count,m.load(0x1c2930,4),m.load(0x1c4288,4))+bytes(m.memory[0x60000+i]for i in range(SIZE))+struct.pack('<224I',*(trace+[0]*(224-len(trace))))
 out=(ctypes.c_uint8*OUT)();lib.primitive_update_run((ctypes.c_uint8*len(payload)).from_buffer_copy(payload),out);got=bytes(out)
 if got!=want:
  for n,b in(('actual',got),('expected',want),('input',payload)):(HERE/f'first_failure.{n}.bin').write_bytes(b)
  raise AssertionError(dict(case=index,entry=hex(entry),mode=mode,variant=(core,primitive),byte=next(i for i,(a,b)in enumerate(zip(got,want))if a!=b)))
 inputs+=payload;expected+=want;actual+=got
for n,b in(('inputs',inputs),('expected',expected),('actual',actual)):(HERE/f'{n}.bin').write_bytes(b)
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',cases=len(cases),original_instructions=instructions,compared_bytes=len(actual),source_pins=pins,input_sha256=sha(HERE/'inputs.bin'),scope=__doc__+' Complete object, live inherited methods and64-bit service arguments compared. No frame cadence, actual child rendering or PS2 runtime claim.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
