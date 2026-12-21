"""Original first-frame prefix and seeded Core transitions over actual retained images."""
from pathlib import Path
import csv,hashlib,importlib.util,json,re,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def load(name,path):s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
elf=load('scene_updates_elf',BASE/'initial_input_contract/source_pin.py');integer=load('scene_updates_integer',BASE/'initial_input_contract/original_integer.py');raw=elf.original();words={};pins={}
sys.path.insert(0,str(BASE/'initial_composition_contract'))
parent=load('scene_updates_original_machine',BASE/'initial_composition_contract/original_runner.py')
ENTRIES={0x14c778,0x14c900,0x14d89c,0x14d900,0x14d930,0x14d95c,0x16f854,0x16f870,0x16f8f4,0x14d6f0,0x14de58,0x14dea4,0x14decc,0x14df1c,0x14e008,0x14e038,0x14e0e4,0x14e15c,0x14fddc,0x150634,0x15065c,0x1506bc}
for relative in('initial_input_contract/export_04','inherited_context_contract/export_01','hit_dispatch_contract/export_03','hit_dispatch_contract/export_04','inherited_context_contract/export_02','background_raster_native/export_03','button_visual_contract/export_01'):
 folder=BASE/relative;entries={int(r['address'],16)for r in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t')};active=False
 for r in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
  pc=int(r['address'],16)
  if pc in entries:active=pc in ENTRIES
  if active or 0x170638<=pc<0x170d44:
   b=bytes.fromhex(r['bytes']);assert len(b)==4 and b==elf.raw(raw,pc,4);words[pc]=int.from_bytes(b,'little')
 for name in('instructions.tsv','functions.tsv','decompiled.c'):p=folder/name;pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
assert ENTRIES<=words.keys()
words[0x14f3d0]=int.from_bytes(elf.raw(raw,0x14f3d0,4),'little') # Stop before executing this exact missing method.
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
classes=[int(x,16)for x in re.findall(r'^ \{0x([0-9a-f]+)u,',(BASE/'bitmap_factory_native/metadata.inc').read_text(),re.M)];assert len(classes)==9
for p in(Path(__file__),HERE/'owner.cpp',HERE/'owner.hpp',HERE/'fixture.cpp',HERE/'verification.json',BASE/'initial_input_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py',BASE/'initial_composition_contract/original_runner.py',BASE/'focus_navigation_contract/original.py',BASE/'focus_navigation_contract/navigation_model.py',BASE/'bitmap_factory_native/metadata.inc',elf.ELF):pins[str(p)]=sha(p)
class Stop(set):
 def __init__(self):super().__init__({0x14f3d0});self.hits=[]
 def __contains__(self,v):
  okay=super().__contains__(v)
  if okay:self.hits.append(v)
  return okay
class Machine(parent.Machine):
 # This integer-only slice uses the existing delay-slot/stop executor with
 # the existing original-data fallback and R5900 arithmetic extensions.
 def run(self,pc):return integer.Machine.run(self,pc)
def write(m,a,b):
 for i,v in enumerate(b):m.memory[a+i]=v
def read(m,a,n):return bytes(m.memory[a+i]for i in range(n))
def no_service(pc):raise AssertionError(('Unimplemented original scene update dependency',hex(pc)))
results=[]
for font in('JAPANESE','EUROPEAN'):
 path=HERE/'host'/f'update_{font}.bin';data=path.read_bytes();h=struct.unpack_from('<8I',data);assert h[:3]==(0x31505553,1,0)and h[6:]==(73,2);root,screen,used=h[3:6];stride=24+3024+44+used;before=data[32:32+stride];after=data[32+stride:32+2*stride];assert len(before)==len(after)==stride
 assert struct.unpack_from('<4I',before)==(0,0,0,0)and struct.unpack_from('<4I',after)==(5,0x14f3d0,5,0x14f3d0)
 m=Machine(include=());m.words=words.copy();m.api=no_service
 for i,cls in enumerate(classes):write(m,cls,before[24+i*336:24+(i+1)*336])
 write(m,0x502ed4,before[24+3024:24+3068]);write(m,0x4000000,before[24+3068:]);m.store(0x502f10,4,640);m.store(0x502f14,4,448);m.store(0x502f28,4,0);m.store(0x10c7508,4,screen);m.stops=Stop();_,prefix_steps=m.invoke(0x14c778,root);assert m.stops.hits==[0x14f3d0]
 expected=b''.join(read(m,cls,336)for cls in classes)+read(m,0x502ed4,44)+read(m,0x4000000,used);assert expected==after[24:],'Original frame prefix differs'
 at=32+2*stride;h2=struct.unpack_from('<8I',data,at);assert h2[:4]==(0x31505553,1,1,root)and h2[7]==44;at+=32
 size=20+0x19c0;states=[data[at+i*size:at+(i+1)*size]for i in range(44)];assert at+44*size==len(data)
 m=Machine(include=());m.words=words.copy();m.api=no_service;write(m,root,states[0][20:]);transition_steps=0
 for index,state in enumerate(states[1:],1):
  _,n=m.invoke(0x14d89c,root);transition_steps+=n;assert struct.unpack_from('<2I',state)==(0,0);assert read(m,root,0x19c0)==state[20:],(font,index)
 assert struct.unpack_from('<I',states[41],8)[0]==1 and struct.unpack_from('<I',states[42],8)[0]==0
 pins[str(path)]=sha(path);results.append(dict(font=font,original_prefix_instructions=prefix_steps,original_transition_instructions=transition_steps,compared_prefix_bytes=len(expected),compared_transition_bytes=43*0x19c0,missing_next_method='14f3d0',transitions=43))
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',results=results,source_pins=pins,scope=__doc__+' First frame stops before unimplemented14f3d0;43 arithmetic invocations use explicit authored start fields, not a recovered product fade request or full frame cadence. No external-service result substitution.')
(HERE/'original_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
