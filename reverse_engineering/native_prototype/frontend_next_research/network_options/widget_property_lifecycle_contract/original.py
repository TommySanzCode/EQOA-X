"""Original Core/Primitive property words with explicit virtual services."""
from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def mod(name,p):s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
source=mod('property_source',HERE/'source.py');integer=mod('property_integer',BASE/'initial_input_contract/original_integer.py')
ARENA=0x2100000;CLASS=0x2400000;SLOTS=(0x84,0x8c,0xa4,0xdc);FUNCTIONS={0x3000000+i*0x100:slot for i,slot in enumerate(SLOTS)}
class Stop(Exception):pass
class Machine(integer.Machine):
 def __init__(self):
  self.data,words,self.pins,_=source.listing();super().__init__(words);self.events=[];self.api=self.service;self.mutations=[];self.fail_at=0;self.zero(CLASS,0x140)
  for entry,slot in FUNCTIONS.items():self.store(CLASS+slot,4,entry)
 def load(self,a,n):
  a&=0xffffffff
  assert n==1 or a%n==0,('Original load alignment',hex(a),n)
  if all(a+i in self.memory for i in range(n)):return super().load(a,n)
  try:return int.from_bytes(source.elf.raw(self.data,a,n),'little')
  except ValueError:return super().load(a,n)
 def store(self,a,n,v):
  assert n==1 or (a&0xffffffff)%n==0,('Original store alignment',hex(a),n)
  return super().store(a,n,v)
 def plain(self,w):
  op,rs,rt,rd,sa,fn=w>>26,w>>21&31,w>>16&31,w>>11&31,w>>6&31,w&63
  if op==0x1e:self.steps+=1;self.r[rt]=self.load((self.r[rs]+integer.signed(w&65535,16))&0xffffffff,16)
  elif op==0x1c and fn==9 and sa==19:self.steps+=1;self.r[rd]=(self.r[rs]^self.r[rt])&((1<<128)-1)
  elif op==0x1c and fn==0x29 and sa==14:self.steps+=1;self.r[rd]=((self.r[rt]>>64)<<64)|(self.r[rs]>>64)
  else:super().plain(w)
 def service(self,entry):
  if entry not in FUNCTIONS:raise AssertionError(('Unknown virtual service',hex(entry)))
  slot=FUNCTIONS[entry];count=2 if slot in(0x84,0x8c)else 1 if slot==0xa4 else 0
  self.events.append([entry,slot,self.r[4]&0xffffffff,count,*self.r[5:5+count]])
  for event,at,n,value in self.mutations:
   if event==len(self.events):self.store(at,n,value)
  if self.fail_at==len(self.events):raise Stop()
 def write(self,a,b):
  for i,v in enumerate(b):self.store(a+i,1,v)
 def bytes(self,a,n):return bytes(self.load(a+i,1)for i in range(n))
