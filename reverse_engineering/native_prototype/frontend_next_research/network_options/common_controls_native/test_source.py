"""Bounded original common-helper ordering vs native services; no live UI claim."""
from pathlib import Path
import csv,ctypes,hashlib,importlib.util,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def load(name,path):s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
source=load('common_original',BASE/'scene_construction_contract/original.py');elf=load('common_elf',BASE/'initial_input_contract/source_pin.py');raw=elf.original();words={};pins={}
for folder,entry in(('initial_input_contract/export_03',0x10a218),('initial_input_contract/export_01',0x137358)):
 d=BASE/folder;entries={int(r['address'],16)for r in csv.DictReader((d/'functions.tsv').read_text().splitlines(),delimiter='\t')};active=False
 for r in csv.DictReader((d/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
  pc=int(r['address'],16)
  if pc in entries:active=pc==entry
  if active:
   b=bytes.fromhex(r['bytes']);assert len(b)==4 and elf.raw(raw,pc,4)==b;words[pc]=int.from_bytes(b,'little')
 for name in('instructions.tsv','functions.tsv','decompiled.c'):p=d/name;pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
for p in(Path(__file__),HERE/'controls.cpp',HERE/'controls.hpp',HERE/'bridge.cpp',elf.ELF,BASE/'scene_construction_contract/original.py',BASE/'initial_composition_contract/original_runner.py',BASE/'focus_navigation_contract/original.py',BASE/'initial_input_contract/original_integer.py'):pins[str(p)]=sha(p)
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',short(HERE/'controls.cpp'),short(HERE/'bridge.cpp'),'-o',str(HERE/'host.dll')],env=env,capture_output=True,text=True);(HERE/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8');r.check_returncode()
dll_directory=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HERE/'host.dll'));lib.common_run.argtypes=[ctypes.POINTER(ctypes.c_uint32)]*2;lib.common_run.restype=ctypes.c_uint
machine=source.Parent(include=());machine.words=words.copy()
prior_expected=sha(HERE/'expected.bin')if(HERE/'expected.bin').exists()else None
def original(row):
 # Reuse the immutable decoded ELF/word view, reset all execution state. This
 # avoids reparsing the same exports for every fixture; no state crosses cases.
 m=machine;m.r=[0]*32;m.memory={};m.f=[0]*32;m.condition=False;m.steps=0;m.hi=m.lo=0;m.events=[];m.trace=[];m.ratios=[];m.visited=set()
 m.write(0x1b8cf0,struct.pack('<4I',*row[6:10]));trace=[]
 def service(pc):
  target=m.r[4]&0xffffffff
  if pc==0x14c93c:
   values=m.props(m.r[5],m.r[6]);assert len(values)==1 and values[0][0]==0x11;value=values[0][1];op=0
  elif pc==0x14d070:value=m.r[5]&0xffffffffffffffff;op=1
  else:raise AssertionError(hex(pc))
  trace.append((op,target,value&0xffffffff,value>>32))
  if len(trace)==row[10]:m.write(0x1b8cf0,struct.pack('<4I',*row[11:15]))
 m.api=service
 signed=lambda x:x-(1<<32)if x&(1<<31)else x
 _,steps=m.invoke(0x137358)if row[0]else m.invoke(0x10a218,signed(row[1]),row[2]|row[3]<<32,row[4]|row[5]<<32)
 out=[0,0,len(trace),len(trace),*[v for event in trace for v in event]];out+=[0]*(132-len(out));out +=[m.load(0x1b8cf0+i*4,4)for i in range(4)]
 return struct.pack('<136I',*out),steps,m.visited
rng=random.Random(0x10a218);cases=[]
for operation in(0,1):
 for globals_ in((1,2,3,4),(1,2,1,4),(0,2,3,4),(1,2,0,4),(0,2,0,4),(0x87654321,2,3,4)):
  for target in(1,3,5,0x87654321):
   for enabled in(0,1,0x100000000,0xffffffffffffffff):
    for mutation in(0,1,2,3,4,5):
     alpha=rng.getrandbits(64);replacement=rng.choice(((1,6,1,8),(3,9,5,10),(0,2,0,4)))
     cases.append([operation,target,enabled&0xffffffff,enabled>>32,alpha&0xffffffff,alpha>>32,*globals_,mutation,*replacement])
actual=bytearray();expected=bytearray();instructions=0;visited=set()
for index,row in enumerate(cases):
 want,steps,seen=original(row);out=(ctypes.c_uint32*136)();lib.common_run((ctypes.c_uint32*15)(*row),out);got=bytes(out)
 if got!=want:
  (HERE/'first_failure.actual.bin').write_bytes(got);(HERE/'first_failure.expected.bin').write_bytes(want);raise AssertionError(dict(case=index,input=row,word=next(i for i in range(136)if got[i*4:i*4+4]!=want[i*4:i*4+4])))
 actual+=got;expected+=want;instructions+=steps;visited.update(seen)
assert visited==set(words),(len(visited),len(words),[hex(a)for a in set(words)-visited])
if prior_expected:assert hashlib.sha256(expected).hexdigest()==prior_expected,'Cached ELF execution changed original results'
(HERE/'actual.bin').write_bytes(actual);(HERE/'expected.bin').write_bytes(expected);(HERE/'inputs.bin').write_bytes(b''.join(struct.pack('<15I',*row)for row in cases))
assert all(sha(p)==h for p,h in pins.items()),'Execution inputs changed during the comparison'
report=dict(status='passed',cases=len(cases),original_instructions=instructions,compared_bytes=len(actual),original_words=len(words),visited_words=len(visited),source_pins=pins,fixture_sha256=sha(HERE/'inputs.bin'),scope=__doc__+' Property and live-class opacity operations are declared services; initialized helper/companion objects, actual property effects, drawing and integration are not supplied by this test.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
