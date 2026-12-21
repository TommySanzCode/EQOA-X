"""Actual normal-frame prefix with real Pane writers, initialized table and no service substitution."""
from pathlib import Path
import hashlib,importlib.util,inspect,json,re,struct,sys,textwrap
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;REF=BASE/'rounded_pointer_contract';sys.path.insert(0,str(REF))
def load(n,p):s=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
original=load('pane_scene_original',REF/'original_runner.py');elf=load('pane_scene_elf',BASE/'initial_input_contract/source_pin.py');raw=elf.original()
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
 def __init__(self):super().__init__({0x1564e4,0x154590,0x154684,0x15dac4,0x15dbbc,0x10dab0,0x10db28,0x136e68,0x1387f0});self.hits=[]
 def __contains__(self,pc):
  found=super().__contains__(pc)
  if found:self.hits.append(pc)
  return found
class Machine(original.Machine):
 def __init__(self):super().__init__();self.words=Words()
focus=original.pane.composition.base
run_source=textwrap.dedent(inspect.getsource(focus.Machine.run));assert run_source.count('self.steps>=100000')==1 and run_source.count('while pc!=0xfffffffc:')==1
run_source=run_source.replace('self.steps>=100000','self.steps>=200000').replace('while pc!=0xfffffffc:','while pc!=0xfffffffc:\n        if pc in self.stops:return');namespace=dict(focus.__dict__);exec(run_source,namespace);Machine.run=namespace['run']
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
table=bytes().join(struct.pack('<I',int(v,16))for v in re.findall(r'0x([0-9a-fA-F]{8})',(BASE/'core_resources_native/original_table.inc').read_text()));assert len(table)==65540
classes=(0x1c28b0,0x1c4208,0x1c6400,0x1c37d8,0x1c7478,0x1c2d08,0x1c2bb0,0x1c2a20,0x1c59f0)
pins={str(p):sha(p)for p in(Path(__file__),elf.ELF,BASE/'initial_input_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py',BASE/'focus_navigation_contract/original.py',BASE/'pane_geometry_contract/original_runner.py',BASE/'initial_composition_contract/original_runner.py',REF/'original_runner.py',REF/'references/FPU.cpp',BASE/'core_resources_native/original_table.inc')};rows=[]
for font in('JAPANESE','EUROPEAN'):
 p=BASE/'scene_event_runtime_native/host'/f'events_{font}.bin';b=p.read_bytes();pins[str(p)]=sha(p);h=struct.unpack_from('<16I',b);assert h[:2]==(0x31564553,1);root=h[2];used=struct.unpack_from('<I',b,64)[0];world=b[68:68+3068+used];m=Machine();m.stops=Stop()
 for i,cls in enumerate(classes):m.write(cls,world[i*336:(i+1)*336])
 m.write(0x502ed4,world[3024:3068]);m.write(0x4000000,world[3068:]);m.write(0x10cd6d0,table);m.store(0x502eac,4,1)
 m.store(0x10e4778,4,0x6000000);m.store(0x6000000,4,0x6000010);m.store(0x6000004,4,0x6000010);m.store(0x6000008,4,511);m.zero(0x6000010,8192);m.store(0x6000010,4,0x70000000)
 for at,v in((0x502f00,0),(0x502f10,640),(0x502f14,448),(0x502f18,0),(0x502f1c,0),(0x502f28,0)):m.store(at,4,v)
 error=None
 try:m.invoke(0x14c778,root)
 except(AssertionError,ValueError)as e:error=str(e)
 final=b''.join(m.bytes(cls,336)for cls in classes)+m.bytes(0x502ed4,44)+b''.join(struct.pack('<I',m.load(at,4))for at in(0x502f00,0x502f18,0x502f1c))+m.bytes(0x4000000,used)
 final+=b''.join(struct.pack('<I',m.load(at,4))for at in(0x10e4778,0x6000000,0x6000004,0x6000008))+m.bytes(0x6000010,8192)+m.bytes(0x10cd6d0,65540)+m.bytes(0x502eac,4)
 dest=HERE/f'probe_{font}.bin';dest.write_bytes(final);rows.append(dict(font=font,root=hex(root),final_queue_count=m.load(root+0x19a0,4),original_instructions=m.steps,stops=list(map(hex,m.stops.hits)),stopped_object=hex(m.r[4]&0xffffffff),return_address=hex(m.r[31]&0xffffffff),error=error,queued_calls=(m.load(0x6000004,4)-0x6000010)//16,unique_fetched_words=len(m.words),final_world_sha256=sha(dest)))
assert all(sha(p)==h for p,h in pins.items());report=dict(status='observed',results=rows,source_pins=pins,scope=__doc__+' Source interpreter adds FPU/aligned-copy semantics already qualified in frozen rounded-pointer recovery and a bounded stop/budget wrapper. Initial table is previously source-recovered full resource. No PS2 runtime/pixel claim.')
(HERE/'original_probe.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
