"""Original Pane draw/update ordering and complete blend packet writes.

Inherited methods, color/geometry writers and submission are explicit isolated
services. Their success is not an integrated renderer/frame completion claim.
"""
from pathlib import Path
import csv,ctypes,hashlib,importlib.util,itertools,json,os,random,struct,subprocess
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def load(n,p):s=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
elf=load('pane_frame_elf',BASE/'initial_input_contract/source_pin.py');integer=load('pane_frame_integer',BASE/'initial_input_contract/original_integer.py');raw=elf.original()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
ENTRIES=(0x1669c8,0x166bac,0x167ba0,0x167bd8,0x167c1c,0x167c8c,0x167de0);words={};pins={};folder=BASE/'pane_geometry_contract/export_01'
entries={int(r['address'],16)for r in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t')};active=False
for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
 pc=int(row['address'],16)
 if pc in entries:active=pc in ENTRIES
 if active:b=bytes.fromhex(row['bytes']);assert b==elf.raw(raw,pc,4);words[pc]=int.from_bytes(b,'little')
assert all(e in words for e in ENTRIES)
for p in(*(folder/n for n in('functions.tsv','instructions.tsv','decompiled.c')),Path(__file__),HERE/'frame.cpp',HERE/'frame.hpp',HERE/'bridge.cpp',elf.ELF,BASE/'initial_input_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py'):pins[str(p)]=sha(p)
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',short(HERE/'frame.cpp'),short(HERE/'bridge.cpp'),'-o',str(HERE/'host.dll')],env=env,capture_output=True,text=True);(HERE/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();dll_directory=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HERE/'host.dll'));lib.pane_frame_run.argtypes=[ctypes.POINTER(ctypes.c_uint8)]*2;lib.pane_frame_run.restype=ctypes.c_uint
SIZE=0x5f00;OUT=24+SIZE+128;rng=random.Random(0x166bac);cases=[];FLAGS=(0x5ef8,0x5ee8,0x5eec,0x5ef0,0x5ef4,0x5ed4,0x5ed8,0x5edc,0x5ee0)
def fixture(bank,mask):
 b=bytearray(rng.randbytes(SIZE));struct.pack_into('<I',b,0x4ec,bank)
 for i,off in enumerate(FLAGS):struct.pack_into('<I',b,off,(0xffffffff if i%2 else 0x80000000)if mask>>i&1 else 0)
 return b
for bank,mask in itertools.product((0,1),range(512)):cases.append(struct.pack('<5I',0x1669c8,0,1,0x14d678,0x1565f4)+fixture(bank,mask))
for bank,mode,at in itertools.product((0,1),range(1,5),range(1,11)):cases.append(struct.pack('<5I',0x1669c8,mode,at,0x14d678,0x1565f4)+fixture(bank,511 if mode!=2 else 0x155))
for entry,bank,variant in itertools.product(ENTRIES[1:],(0,1),range(8)):
 b=fixture(bank,511)
 for off,v in((0x5dc,(0,1,2,3,0x7fffffff,0x80000000,0xffffffff,0xfffffffe)[variant]),(0x5ee4,(0xffffffff,0,1,2,3,0x7fffffff,0x80000000,0xfffffffe)[variant])):struct.pack_into('<I',b,off,v)
 cases.append(struct.pack('<5I',entry,variant%5,1+variant%3,0x700100 if variant==7 else 0x14d678,0x700200 if variant==6 else 0x1565f4)+b)
instructions=compared=0;input_hash=hashlib.sha256();actual_hash=hashlib.sha256()
for index,payload in enumerate(cases):
 entry,mode,at,parent,update=struct.unpack_from('<5I',payload);image=payload[20:];m=integer.Machine(words);m.memory.update({0x60000+i:v for i,v in enumerate(image)});m.store(0x1c4280,4,parent);m.store(0x1c4288,4,update);trace=[]
 def service(pc):
  assert pc in(0x14d678,0x1565f4,0x700100,0x700200,0x167e6c,0x169950,0x171828),hex(pc)
  trace.extend((pc,m.r[4]&0xffffffff))
  if len(trace)//2==at:
   if mode==1:m.store(0x604ec,4,m.load(0x604ec,4)^1)
   elif mode==2:
    for off in FLAGS:m.store(0x60000+off,4,m.load(0x60000+off,4)^0xffffffff)
   elif mode==3:m.store(0x1c4280,4,0x700100);m.store(0x1c4288,4,0x700200);m.store(0x605dc,4,0xffffffff);m.store(0x65ee4,4,0x80000000)
   elif mode==4:m.store(0x605dc,4,0x80000000);m.store(0x65ee4,4,0x7fffffff)
 m.api=service;m.invoke(entry,0x60000);instructions+=m.steps;count=len(trace)//2
 want=struct.pack('<6I',0,0,count,count,m.load(0x1c4280,4),m.load(0x1c4288,4))+bytes(m.memory[0x60000+i]for i in range(SIZE))+struct.pack('<32I',*(trace+[0]*(32-len(trace))))
 out=(ctypes.c_uint8*OUT)();lib.pane_frame_run((ctypes.c_uint8*len(payload)).from_buffer_copy(payload),out);got=bytes(out)
 if got!=want:
  for n,b in(('actual',got),('expected',want),('input',payload)):(HERE/f'first_failure.{n}.bin').write_bytes(b)
  raise AssertionError(dict(case=index,entry=hex(entry),mode=mode,at=at,byte=next(i for i,(a,b)in enumerate(zip(got,want))if a!=b)))
 input_hash.update(payload);actual_hash.update(got);compared+=len(got)
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',cases=len(cases),original_instructions=instructions,compared_bytes=compared,input_sha256=input_hash.hexdigest(),actual_sha256=actual_hash.hexdigest(),source_pins=pins,scope=__doc__+' Full owned0x5f00 bytes, both banks/all512 masks, dynamic flag/bank/parent mutations and original20 blend words. No pixel, actual queue lifetime, complete-pane or PS2 runtime claim; large aggregate buffers are hashed incrementally, not retained.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
