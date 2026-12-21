"""Execute original circular child-list helpers with explicit allocator/free.

Every exported word is checked against the user's exact NTGUI2.ELF before use.
Allocation liveness and service records are authored resource observations;
original list node bytes and composite fields are always read from execution.
"""
from pathlib import Path
import csv,hashlib,importlib.util,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def load_module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
base=load_module('links_integer_machine',BASE/'initial_input_contract/original_integer.py')
pin=load_module('links_elf_mapper',BASE/'focus_navigation_contract/source_pin.py')
PARENTS=(0x100000,0x102000);NPOOL=72
IDS=tuple(p+0x840 for p in PARENTS)+tuple(0x200000+32*i for i in range(NPOOL))
def program():
 data=pin.original();words={};inputs={}
 for path in sorted(HERE.glob('export_*/instructions.tsv')):
  inputs[str(path.relative_to(HERE))]=hashlib.sha256(path.read_bytes()).hexdigest()
  for row in csv.DictReader(path.read_text().splitlines(),delimiter='\t'):
   a=int(row['address'],16);b=bytes.fromhex(row['bytes']);assert len(b)==4
   p=pin.offset(data,a,4);assert data[p:p+4]==b,hex(a)
   if a in words:assert words[a]==int.from_bytes(b,'little')
   words[a]=int.from_bytes(b,'little')
 for a in(0x11b6f0,0x11b728):words.pop(a)
 return data,words,inputs
class Oracle(base.Machine):
 def __init__(self,seed=1,parent_ids=PARENTS,pool_base=0x200000):
  self.parents=tuple(parent_ids);self.ids=tuple(p+0x840 for p in self.parents)+tuple(pool_base+32*i for i in range(NPOOL));self.sentinels=len(self.parents)
  _,words,self.pins=program();super().__init__(words);self.api=self.service;self.live=[True]*self.sentinels+[False]*NPOOL;self.events=[];self.fail_allocate=False;self.instructions=0
  for i,id in enumerate(self.ids):
   for j in range(8):self.store(id+j*4,4,(seed*0x9e3779b9+i*0x1020304+j*0x112233)&0xffffffff)
  for p in self.parents:self.store(p+0x864,4,0)
 def service(self,a):
  if a==0x11b6f0:
   assert self.r[4]==32;ix=next((i for i in range(self.sentinels,len(self.ids))if not self.live[i]),None)
   id=0 if self.fail_allocate or ix is None else self.ids[ix]
   self.events.append([1,32,id]);self.r[2]=id
   if id:self.live[ix]=True
  elif a==0x11b728:
   id=self.r[4]&0xffffffff;ix=self.ids.index(id);assert ix>=self.sentinels and self.live[ix]
   self.events.append([2,id,0]);self.live[ix]=False
  else:raise AssertionError(('Unowned service',hex(a)))
 def snapshot(self,result):
  out=[result]
  for i,id in enumerate(self.ids):out.extend([int(self.live[i]),*[self.load(id+4*j,4)for j in range(8)]])
  out.extend(self.load(p+0x864,4)for p in self.parents);out.append(len(self.events));out.extend(v for r in self.events for v in r);return out
 def operation(self,op,a,b,c):
  self.fail_allocate=bool(c);result=0xdecafbad;addr=None;args=()
  if op==0:addr=0x152678;args=(self.ids[a],)
  elif op==1:addr=0x150cbc;args=(self.parents[a],b)
  elif op==2:addr=0x150d08;args=(self.parents[a],b)
  elif op==3:addr=0x14fa50;args=(self.parents[a],b)
  elif op==4:addr=0x15268c;args=(b,self.ids[a])
  elif op==5:addr=0x1526f0;args=(self.ids[a],)
  elif op==6:addr=0x152720;args=(self.ids[a],self.ids[b])
  elif op==7:self.store(self.parents[a]+0x854,4,b)
  elif op==8:self.store(self.parents[a]+0x864,4,b)
  else:raise ValueError(op)
  if addr:
   value,steps=self.invoke(addr,*args);self.instructions+=steps
   if op in(1,4):result=value&0xffffffff
  return self.snapshot(result)
