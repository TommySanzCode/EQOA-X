"""Original normal-frame prefix through actual command queue, stopping before missing class methods."""
from pathlib import Path
import hashlib,importlib.util,inspect,json,struct,sys,textwrap
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def load(name,p):s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
elf=load('draw_probe_elf',BASE/'initial_input_contract/source_pin.py');integer=load('draw_probe_integer',BASE/'initial_input_contract/original_integer.py');raw=elf.original()
class Words(dict):
 def __missing__(self,pc):
  if pc&3:raise KeyError(pc)
  value=int.from_bytes(elf.raw(raw,pc,4),'little');self[pc]=value;return value
 def __contains__(self,pc):
  if dict.__contains__(self,pc):return True
  if pc&3:return False
  try:b=elf.raw(raw,pc,4)
  except ValueError:return False
  self[pc]=int.from_bytes(b,'little');return True
class Stop(set):
 def __init__(self):super().__init__({0x1564e4,0x154590,0x154684,0x1669c8,0x166bac,0x15dac4,0x15dbbc,0x10dab0,0x10db28,0x136e68,0x1387f0});self.hits=[]
 def __contains__(self,pc):
  found=super().__contains__(pc)
  if found:self.hits.append(pc)
  return found
class Machine(integer.Machine):
 def plain(self,w):
  op=w>>26
  if op not in(0x1a,0x1b,0x2c,0x2d):return super().plain(w)
  # Only the observed fully aligned LDL/LDR/SDL/SDR pair endpoints are
  # supported. Do not infer general unaligned instructions from these cases.
  rs=w>>21&31;rt=w>>16&31;imm=integer.signed(w&65535,16);a=(self.r[rs]+imm)&0xffffffff
  self.steps+=1
  if op in(0x1a,0x2c):assert a&7==7,(hex(self.pc),hex(a));a-=7
  else:assert a&7==0,(hex(self.pc),hex(a))
  if op in(0x1a,0x1b):self.r[rt]=self.load(a,8)
  else:self.store(a,8,self.r[rt])
  self.r[0]=0
 def load(self,a,n):
  a&=0xffffffff
  if all(a+i in self.memory for i in range(n)):return super().load(a,n)
  return int.from_bytes(elf.raw(raw,a,n),'little')
run_source=textwrap.dedent(inspect.getsource(integer.Machine.run));assert run_source.count('self.steps>=20000')==1
run_source=run_source.replace('self.steps>=20000','self.steps>=200000');namespace=dict(integer.__dict__);exec(run_source,namespace);Machine.run=namespace['run']
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
classes=(0x1c28b0,0x1c4208,0x1c6400,0x1c37d8,0x1c7478,0x1c2d08,0x1c2bb0,0x1c2a20,0x1c59f0)
pins={str(p):sha(p)for p in(Path(__file__),BASE/'initial_input_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py',elf.ELF)};rows=[]
for font in('JAPANESE','EUROPEAN'):
 p=BASE/'scene_event_runtime_native/host'/f'events_{font}.bin';b=p.read_bytes();pins[str(p)]=sha(p);h=struct.unpack_from('<16I',b);assert h[:2]==(0x31564553,1);root=h[2];used=struct.unpack_from('<I',b,64)[0];world=b[68:68+3068+used];m=Machine(Words());m.stops=Stop()
 def write(a,data):
  for i,v in enumerate(data):m.memory[a+i]=v
 for i,cls in enumerate(classes):write(cls,world[i*336:(i+1)*336])
 write(0x502ed4,world[3024:3068]);write(0x4000000,world[3068:])
 m.store(0x10e4778,4,0x6000000);m.store(0x6000000,4,0x6000010);m.store(0x6000004,4,0x6000010);m.store(0x6000008,4,511);m.zero(0x6000010,8192);m.store(0x6000010,4,0x70000000)
 for at,v in((0x502f00,0),(0x502f10,640),(0x502f14,448),(0x502f18,0),(0x502f1c,0),(0x502f28,0)):m.store(at,4,v)
 error=None
 try:m.invoke(0x14c778,root)
 except(AssertionError,ValueError)as e:error=str(e)
 final=b''.join(bytes(m.memory[cls+i]for i in range(336))for cls in classes)+bytes(m.memory[0x502ed4+i]for i in range(44))+b''.join(struct.pack('<I',m.load(at,4))for at in(0x502f00,0x502f18,0x502f1c))+bytes(m.memory[0x4000000+i]for i in range(used))
 final+=b''.join(struct.pack('<I',m.load(at,4))for at in(0x10e4778,0x6000000,0x6000004,0x6000008))+bytes(m.memory[0x6000010+i]for i in range(8192))
 dest=HERE/f'probe_{font}.bin';dest.write_bytes(final)
 rows.append(dict(font=font,root=hex(root),final_queue_count=m.load(root+0x19a0,4),original_instructions=m.steps,stops=list(map(hex,m.stops.hits)),stopped_object=hex(m.r[4]&0xffffffff),return_address=hex(m.r[31]&0xffffffff),error=error,queued_calls=(m.load(0x6000004,4)-0x6000010)//16,unique_fetched_words=len(m.words),final_world_sha256=sha(dest)))
assert all(sha(p)==h for p,h in pins.items());report=dict(status='observed',results=rows,source_pins=pins,scope=__doc__+' No successful external-service substitution; raw source integer execution, no PS2 runtime claim.')
(HERE/'original_probe.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
