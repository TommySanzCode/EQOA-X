"""Read-only original first-frame dependency probe over the frozen retained scene."""
from pathlib import Path
import hashlib,importlib.util,inspect,json,struct,sys,textwrap
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def load(name,p):s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
elf=load('pump_probe_elf',BASE/'initial_input_contract/source_pin.py');integer=load('pump_probe_integer',BASE/'initial_input_contract/original_integer.py');raw=elf.original()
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
 def __init__(self):super().__init__({0x14fcfc,0x14fd98,0x171828,0x10dab0,0x10db28,0x136e68,0x1387f0});self.hits=[]
 def __contains__(self,pc):
  found=super().__contains__(pc)
  if found:self.hits.append(pc)
  return found
class Machine(integer.Machine):
 def load(self,a,n):
  a&=0xffffffff
  if all(a+i in self.memory for i in range(n)):return super().load(a,n)
  return int.from_bytes(elf.raw(raw,a,n),'little')
# Preserve the frozen interpreter. This probe's only run-loop change is its
# safety limit:50 real queued records exceed the earlier20,000-word bound.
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
 write(0x502ed4,world[3024:3068]);write(0x4000000,world[3068:]);m.store(0x502f10,4,640);m.store(0x502f14,4,448);m.store(0x502f28,4,0)
 before=m.load(root+0x19a0,4);error=None
 try:m.invoke(0x14c778,root)
 except (AssertionError,ValueError)as e:error=str(e)
 final=b''.join(bytes(m.memory[cls+i]for i in range(336))for cls in classes)+bytes(m.memory[0x502ed4+i]for i in range(44))+bytes(m.memory[0x4000000+i]for i in range(used));dest=HERE/f'probe_{font}.bin';dest.write_bytes(final)
 rows.append(dict(font=font,root=hex(root),initial_queue_count=before,final_queue_count=m.load(root+0x19a0,4),original_instructions=m.steps,stops=list(map(hex,m.stops.hits)),error=error,unique_fetched_words=len(m.words),final_world_sha256=sha(dest)))
assert all(sha(p)==h for p,h in pins.items());report=dict(status='observed',results=rows,source_pins=pins,scope=__doc__+' Integer instructions fetched from original ELF; unmapped reads/unknown instructions stop. No PS2 runtime, pad, graphics or successful external service is emulated.')
(HERE/'original_probe.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
