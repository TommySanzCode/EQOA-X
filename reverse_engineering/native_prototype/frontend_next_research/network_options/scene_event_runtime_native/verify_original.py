"""Actual retained event/timer sequence versus original instructions; stop before missing action body."""
from pathlib import Path
import csv,hashlib,importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def load(name,p):s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
elf=load('scene_event_elf',BASE/'initial_input_contract/source_pin.py');integer=load('scene_event_integer',BASE/'initial_input_contract/original_integer.py');geo=load('scene_event_geometry_words',BASE/'live_geometry_native/source.py');raw=elf.original();words=geo.program()[0];pins={}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def exports(folder,selected):
 entries={int(row['address'],16)for row in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t')};active=False
 for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
  at=int(row['address'],16)
  if at in entries:active=at in selected
  if active:
   b=bytes.fromhex(row['bytes']);assert len(b)==4 and b==elf.raw(raw,at,4);value=int.from_bytes(b,'little');assert at not in words or words[at]==value;words[at]=value
 for name in('functions.tsv','instructions.tsv','decompiled.c'):p=folder/name;pins[str(p)]=sha(p)
exports(BASE/'initial_input_contract/export_03',{0x162960,0x16f854,0x151524})
exports(BASE/'initial_input_contract/export_04',{0x14e434})
exports(BASE/'event_timers_contract/export_01',{0x11b6f0,0x11b728,0x14b164,0x151b00,0x151b6c,0x151bd8,0x151e34,0x151ec4})
exports(HERE/'export_01',{0x14b680,0x14b6a4,0x14c648,0x14d74c,0x14d778,0x14eb40,0x14ee3c,0x14eed4,0x14ef48,0x14efd0,0x14f53c,0x162a8c,0x109fb0})
for p in(Path(__file__),HERE/'verification.json',HERE/'owner.cpp',HERE/'owner.hpp',HERE/'callbacks.cpp',HERE/'callbacks.hpp',HERE/'fixture.cpp',HERE/'export_selected.py',HERE/'export_01.run.json',BASE/'event_timers_contract/export_selected.py',BASE/'initial_screen/ExportSelected.java',BASE/'initial_input_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py',BASE/'live_geometry_native/source.py',elf.ELF):pins[str(p)]=sha(p)
for p,h in json.loads((HERE/'verification.json').read_text())['source_pins'].items():assert sha(p)==h;pins[p]=h
CLASSES=(0x1c28b0,0x1c4208,0x1c6400,0x1c37d8,0x1c7478,0x1c2d08,0x1c2bb0,0x1c2a20,0x1c59f0)
ALLOC=0x30000010;FREE=0x30000020;BALANCE=0x10bde70
class Machine(integer.Machine):
 def load(self,a,n):
  a&=0xffffffff
  if all(a+i in self.memory for i in range(n)):return super().load(a,n)
  return int.from_bytes(elf.raw(raw,a,n),'little')
class Stop(set):
 def __init__(self,address):super().__init__({address});self.hits=[]
 def __contains__(self,address):
  found=super().__contains__(address)
  if found:self.hits.append(address)
  return found
def write(m,at,data):
 for i,v in enumerate(data):m.memory[at+i]=v
def read(m,at,n):return bytes(m.memory[at+i]for i in range(n))
rows=[]
for font in('JAPANESE','EUROPEAN'):
 p=HERE/'host'/f'events_{font}.bin';data=p.read_bytes();pins[str(p)]=sha(p);h=struct.unpack_from('<16I',data);assert h[:2]==(0x31564553,1)and h[7:14]==(12,9,11,0x19c0,0xa30,32,128);root,screen,button,record,initial_used=h[2:7];at=64
 used=struct.unpack_from('<I',data,at)[0];assert used==initial_used;at+=4;initial=data[at:at+3068+used];at+=3068+used;m=Machine(words.copy());m.memory={};m.r=[0]*32;m.hi=m.lo=0
 for i,cls in enumerate(CLASSES):write(m,cls,initial[i*336:(i+1)*336])
 write(m,0x502ed4,initial[3024:3068]);write(m,0x4000000,initial[3068:]);m.store(BALANCE,4,0);m.store(0x10bde5c,4,ALLOC);m.store(0x10bde68,4,FREE)
 slots=[];trace=[];counts=[0,0,0];steps=0;compared=0;source_calls=0
 def service(pc):
  global used
  if pc==ALLOC:
   assert m.r[4]==32;counts[0]+=1;slot=next((s for s in slots if not s[1]),None)
   if slot is None:
    slot=[0x4000000+used,True];slots.append(slot);used+=32;m.zero(slot[0],32)
   else:slot[1]=True
   m.r[2]=slot[0];trace.append((0x11b6f0,slot[0],32,m.load(BALANCE,4)))
  elif pc==FREE:
   ident=m.r[4]&0xffffffff;slot=next(s for s in slots if s[0]==ident);assert slot[1];slot[1]=False;counts[1]+=1;trace.append((0x11b728,ident,0,m.load(BALANCE,4)))
  elif pc==0x1acc20:counts[2]+=1;assert m.r[4]==0x4fcda8;trace.append((pc,0x4fcda8,0,m.load(BALANCE,4)))
  else:raise AssertionError(('Unavailable original dependency',hex(pc)))
 m.api=service
 for index in range(12):
  kind,entry,clock,typ,x,y,wheel,reserved=struct.unpack_from('<8I',data,at);at+=32;assert reserved==0;m.store(0x502efc,4,clock);source=0xaabbccdd00000000;m.stops=set()
  if kind==1:
   payload=struct.pack('<10I',typ|0x5a5a0000,0x10203040,0x55667788,0x11223344,1,x,y,0x87654321,wheel,0xaabbccdd);write(m,record,payload);method=m.load(m.load(button+0x4c,4)+0xbc,4);assert method==entry;source,n=m.invoke(method,button,record,0,0)
  elif kind==2:assert entry==0x151bd8;_,n=m.invoke(entry,root+0x9d0)
  elif kind==3:_,n=m.invoke(entry,button)
  else:
   assert kind==5 and entry==0x14ee3c;head=m.load(button+0x59c,4);missing=m.load(head+0x10,4);m.words[missing]=int.from_bytes(elf.raw(raw,missing,4),'little');m.stops=Stop(missing);_,n=m.invoke(entry,root,button,0);assert m.stops.hits==[missing];assert m.r[4]==button and m.load(m.r[6],4)==9;assert[m.load(m.r[6]+off,4)for off in(4,8)]==[55,85]
  steps+=n;source_calls+=1;prefix=kind==5;expected_header=(6 if prefix else 0,missing if prefix else 0,0,0,4 if prefix else 0,missing if prefix else 0,used,m.load(BALANCE,4),*counts,len(slots),len(trace),source&0xffffffff,source>>32)
  expected=bytearray(struct.pack('<15I',*expected_header));expected+=read(m,root,h[10])+read(m,button,h[11])
  for i in range(32):
   if i<len(slots):ident,live=slots[i];expected+=struct.pack('<2I',ident,int(live))+read(m,ident,32)
   else:expected+=bytes(40)
  expected+=b''.join(struct.pack('<4I',*row)for row in trace)+bytes((128-len(trace))*16);actual=data[at:at+len(expected)]
  if actual!=expected:
   for name,b in(('actual',actual),('expected',expected)):(HERE/'host'/f'first_failure_{font}_{index}.{name}.bin').write_bytes(b)
   raise AssertionError(dict(font=font,step=index,kind=kind,entry=hex(entry),byte=next(i for i,(a,b)in enumerate(zip(actual,expected))if a!=b)))
  at+=len(expected);compared+=len(expected)
 final_used=struct.unpack_from('<I',data,at)[0];at+=4;assert final_used==used
 expected=b''.join(read(m,cls,336)for cls in CLASSES)+read(m,0x502ed4,44)+read(m,0x4000000,used);assert data[at:]==expected;compared+=len(expected);at+=len(expected);assert at==len(data)
 assert counts==[3,2,0]and m.load(BALANCE,4)==1 and sum(int(s[1])for s in slots)==1
 rows.append(dict(font=font,completed_original_operations=11,stopped_original_action_prefixes=1,original_instructions=steps,compared_bytes=compared,first_missing_action=hex(missing),allocation_calls=counts[0],release_calls=counts[1],new_slots=len(slots)))
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',results=rows,original_instructions=sum(r['original_instructions']for r in rows),compared_bytes=sum(r['compared_bytes']for r in rows),source_pins=pins,scope=__doc__+' Initial constructor state, event deliveries, clock words and resource addresses are explicit platform/fixture inputs. All live class gates/Core/Button/timer/hook/list instructions execute; allocation/free wrappers use real resource sinks. Full root/button/timer state, ordered resource records and final class/global/arena bytes compared. Application action body, root pump/pad/rendering and original timing remain unavailable. Counter starts at an authored shared-wrapper balance, not a recovered full-process value.')
(HERE/'original_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
