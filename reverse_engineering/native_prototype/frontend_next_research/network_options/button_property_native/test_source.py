"""Execute original Button notification with explicit parent/nested services.

Unwritten label slots are tested both as unavailable caller evidence and with
explicit authored caller-stack bytes. Neither proves the real original caller
stack values; the preservation gap remains open.
"""
from pathlib import Path
import csv,ctypes as C,hashlib,importlib.util,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def module(name,path):s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
source=module('button_source_machine',BASE/'scene_construction_contract/original.py');elf=module('button_source_elf',BASE/'initial_input_contract/source_pin.py');raw=elf.original();words={};pins={}
for folder,wanted in(('button_visual_contract/export_01',{0x1623f0,0x14b778,0x16f854}),('initial_composition_contract/export_02',{0x19fe68})):
 d=BASE/folder;entries={int(r['address'],16)for r in csv.DictReader((d/'functions.tsv').read_text().splitlines(),delimiter='\t')};active=False
 for row in csv.DictReader((d/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
  pc=int(row['address'],16)
  if pc in entries:active=pc in wanted
  if active:b=bytes.fromhex(row['bytes']);assert b==elf.raw(raw,pc,4);words[pc]=int.from_bytes(b,'little')
 for name in('functions.tsv','instructions.tsv','decompiled.c'):p=d/name;pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
class Gap(Exception):pass
class Machine(source.Parent):
 def store(self,address,count,value):
  super().store(address,count,value)
  if not getattr(self,'observe',False):return
  base=0x80000-0x850+0x400
  for i in range(64):
   if address==base+i*16 and count>=4:self.keys|=1<<i
   if address==base+i*16+8 and count>=8:self.values|=1<<i
m=Machine(include=());m.words=words.copy()
def oracle(blob):
 lo,hi,seed=struct.unpack_from('<3I',blob);parent_value=lo|hi<<32;m.observe=False;m.r=[0]*32;m.f=[0]*32;m.memory={};m.condition=False;m.visited=set();m.steps=0;m.hi=m.lo=0;m.trace=[];m.ratios=[]
 for i in range(3):m.write(0x2100000+i*0x100000,blob[12+i*0xa30:12+(i+1)*0xa30])
 m.r[29]=0x80000;m.r[31]=0xfffffffc;m.r[28]=0x50a7f0;m.r[4:7]=[0x2100000,0x2200000,0x2300000];m.zero(0x7c000,0x4000);m.store(0x1c42d0,4,0x15662c)
 base=0x80000-0x850+0x400;m.write(base,bytes([0xa5])*1024);m.keys=m.values=(1<<64)-1 if seed else 0
 if seed:
  for i in range(64):m.write(base+i*16,struct.pack('<IIQ',0xdead0000+i,0xa5a5a5a5,(0xa1b2c3d400000000+i*0x12345678)&0xffffffffffffffff))
 trace=[];missing=0;status=failed=0
 def api(entry):
  nonlocal missing,status,failed
  target=m.r[4]&0xffffffff
  if entry==0x15662c:trace.extend((0,entry,target));m.r[2]=parent_value
  elif entry in(0x14d160,0x1629fc,0x162a50):trace.extend((1,entry,target))
  elif entry==0x14c93c:
   count=m.r[6]&0xffffffff;values=m.props(m.r[5],count)
   if target==0x2700000:
    for i in range(count):
     if not(m.keys&m.values&(1<<i)):missing=i;status=6;failed=0x1628a0;raise Gap()
   trace.extend((2,target,count))
   for key,value in values:
    color=m.bytes(value&0xffffffff,16)if key in(0x12,0x39,0xc8)else bytes(16);trace.extend((key,value&0xffffffff,value>>32,*struct.unpack('<4I',color)))
  else:raise AssertionError(hex(entry))
 m.api=api;m.observe=True
 try:m.run(0x1623f0)
 except Gap:pass
 m.observe=False
 # Exact original counts live in s5/s6, including the label write-index defect.
 pane=m.r[21]&0xffffffff;label=m.r[22]&0xffffffff
 # Successful epilogue restores these registers; observe counts at their final
 # transaction/before restore instruction instead through a captured run stop.
 if not status:pane=m.final_pane;label=m.final_label
 value=0x1122334455667788 if status else m.r[2]&0xffffffffffffffff;mask=m.keys&m.values
 header=[status,failed,pane,label,mask&0xffffffff,mask>>32,missing,value&0xffffffff,value>>32,len(trace),0,0]
 result=struct.pack('<12I',*header)+b''.join(m.bytes(0x2100000+i*0x100000,0xa30)for i in range(3))+struct.pack('<4096I',*(trace+[0]*(4096-len(trace))))
 return result,m.steps,set(m.visited)
# Observe final s5/s6 just before the first epilogue restore. Locate the exact
# exported LD s5 rather than relying on Ghidra body_bytes or a guessed extent.
epilogue=[pc for pc,w in words.items()if w>>26==0x37 and (w>>16&31)==21 and (w>>21&31)==29];assert len(epilogue)==1,epilogue
plain=Machine.plain
def observed_plain(self,w):
 if self.pc==epilogue[0]:self.final_pane=self.r[21]&0xffffffff;self.final_label=self.r[22]&0xffffffff
 plain(self,w)
Machine.plain=observed_plain
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
for p in(Path(__file__),HERE/'properties.cpp',HERE/'properties.hpp',HERE/'bridge.cpp',elf.ELF,BASE/'scene_construction_contract/original.py',BASE/'initial_composition_contract/original_runner.py',BASE/'focus_navigation_contract/original.py',BASE/'initial_input_contract/original_integer.py'):pins[str(p)]=sha(p)
def short(p):
 b=C.create_unicode_buffer(32768);n=C.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',short(HERE/'properties.cpp'),short(HERE/'bridge.cpp'),'-o',str(HERE/'host.dll')],env=env,capture_output=True,text=True);(HERE/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();dll_path=os.add_dll_directory('C:/msys64/mingw64/bin');lib=C.CDLL(str(HERE/'host.dll'));lib.button_run.argtypes=[C.c_void_p,C.c_void_p]
rng=random.Random(0x1623f0);cases=steps=compared=gaps=0;actual=bytearray();expected=bytearray();inputs=bytearray();visited=set()
mutations=[(),*( (x,)for x in(0x91c,0x5a0,0x5ac,0x990,0x950,0x9a0,0x960,0x9c0,0x980,0x9d4,0x9d8,0x9dc,0x9e0,0x9f8,0xa24,0xa28)),(0x990,0x9c0),(0x950,0x980),(0x9c0,0x9f8),(0x990,0x9c0,0xa24),tuple((0x5a0,0x5ac,0x990,0x950,0x9a0,0x960,0x9c0,0x980,0x9d4,0x9d8,0x9dc,0x9e0,0x9f8,0xa24,0xa28))]
for seed in(0,1):
 for mode in(0,1,2,3,0xffffffff):
  for flag in(0,1):
   for changes in mutations:
    previous=bytearray(rng.randbytes(0xa30));desired=bytearray(previous);live=bytearray(rng.randbytes(0xa30));struct.pack_into('<I',live,0x91c,mode);struct.pack_into('<I',live,0x920,flag);struct.pack_into('<2I',live,0x910,0x2600000,0x2700000)
    for offset in changes:
     width=16 if offset in(0x990,0x950,0x9a0,0x960,0x9c0,0x980)else 8 if offset==0x5a0 else 4;desired[offset:offset+width]=rng.randbytes(width)
    value=rng.getrandbits(64);blob=struct.pack('<3I',value&0xffffffff,value>>32,seed)+live+desired+previous;want,n,seen=oracle(blob);out=C.create_string_buffer(len(want));lib.button_run(C.create_string_buffer(blob),out);got=out.raw
    if got!=want:
     (HERE/'first_failure.actual.bin').write_bytes(got);(HERE/'first_failure.expected.bin').write_bytes(want);(HERE/'first_failure.input.bin').write_bytes(blob);detail=dict(case=cases,mode=mode,flag=flag,seed=seed,changes=changes,offset=next(i for i,(a,b)in enumerate(zip(got,want))if a!=b));(HERE/'first_failure.json').write_text(json.dumps(detail,indent=2)+'\n',encoding='utf-8');raise AssertionError(detail)
    actual+=got;expected+=want;inputs+=blob;cases+=1;steps+=n;compared+=len(want);gaps+=struct.unpack_from('<I',got)[0]==6;visited.update(seen)
assert all(sha(p)==h for p,h in pins.items());(HERE/'actual.bin').write_bytes(actual);(HERE/'expected.bin').write_bytes(expected);(HERE/'inputs.bin').write_bytes(inputs)
report=dict(status='passed',cases=cases,original_instructions=steps,compared_bytes=compared,unknown_caller_stack_cases=gaps,visited_words=len(visited),source_pins=pins,scope=__doc__)
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
