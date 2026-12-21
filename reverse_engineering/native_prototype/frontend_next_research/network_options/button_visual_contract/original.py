"""Execute original active-button and integer transition code with explicit sinks."""
from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;RESEARCH=HERE.parent
spec=importlib.util.spec_from_file_location('button_composition_machine',RESEARCH/'initial_composition_contract/original_runner.py')
sys.path.insert(0,str(RESEARCH/'initial_composition_contract'))
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
from source import listing
MASK=(1<<64)-1
OBJ=0x2100000;PANE=0x2200000;LABEL=0x2300000;EVENT=0x2400000;OLD=0x2500000;NEW=0x2600000
def signed(v,bits=64):v&=(1<<bits)-1;return v-(1<<bits)if v>>(bits-1)else v
class Machine(base.Machine):
 def __init__(self):
  super().__init__();data,words,_,_=listing();self.data=data;self.words=words
  # Keep only actual owned arithmetic/button functions; inherited behavior,
  # child creation/draw and property delivery are separately recorded services.
  self.words={a:w for a,w in words.items()if 0x161dbc<=a<0x162394 or 0x1623f0<=a<0x1628fc or 0x162960<=a<0x1629fc or 0x162a8c<=a<0x162ac8 or 0x16f838<=a<0x16f930 or 0x16fa0c<=a<0x16fb58 or 0x170638<=a<0x170d44 or 0x14b778<=a<0x14b798 or 0x14b6c8<=a<0x14b6d0 or 0x19fe68<=a<0x19fefc}
  self.events=[];self.inherited=0;self.api=self.service
  self.zero(OBJ,0xa30);self.store(OBJ+0x910,4,PANE);self.store(OBJ+0x914,4,LABEL)
 def service(self,address):
  r=self.r;target=r[4]&0xffffffff
  if address==0x14b6c8:self.events.extend([4])
  elif address==0x14c778:self.events.extend([5,0 if target==PANE else 1]);assert target in(PANE,LABEL)
  elif address==0x14c93c:
   self.events.extend([3,0 if target==PANE else 1,r[6]])
   for prop,value in self.props(r[5],r[6]):
    self.events.append(prop)
    if prop in(0x12,0x39,0xc8):self.events.extend(self.bytes(value,16))
    else:self.events.append(signed(value))
  elif address==self.load(0x1c42c4,4):self.events.extend([0,self.load(EVENT,2)]);r[2]=self.inherited&MASK
  elif address==self.load(0x1c4304,4):self.events.extend([1])
  elif address==self.load(0x1c42d0,4):self.events.extend([2]);r[2]=self.inherited&MASK
  elif address==0x14d160:self.events.extend([6])
  else:raise AssertionError(('Unknown actual service',hex(address)))
 def snapshot(self,result):
  return [signed(self.load(OBJ+0x91c,4),32),self.load(OBJ+0x920,4),*[signed(self.load(OBJ+0x928+8*i,8))for i in range(4)],signed(result),len(self.events),*self.events]
 def command(self,line):
  op,*args=line.split();v=list(map(int,args));self.events=[]
  if op=='C':
   for k,off in enumerate((0x950,0x960,0x980,0x990,0x9a0,0x9c0)):self.write(OBJ+off,bytes(v[k*16:k*16+16]))
   self.store(OBJ+0x970,4,v[96]);self.store(OBJ+0x9b0,4,v[97]);return None
  if op=='S':
   self.store(OBJ+0x91c,4,v[0]);self.store(OBJ+0x920,4,v[1])
   for i in range(4):self.store(OBJ+0x928+8*i,8,v[2+i])
   return None
  if op=='I':self.store(OBJ+0x920,4,0);result,n=self.invoke(0x16f838,OBJ+0x928);result=0
  elif op=='E':self.store(EVENT,2,v[0]);self.inherited=v[1];result,n=self.invoke(0x162960,OBJ,EVENT)
  elif op=='R':result,n=self.invoke(0x162a8c,OBJ);result=0
  elif op=='D':result,n=self.invoke(0x1621bc,OBJ);result=0
  elif op=='U':
   self.write(OLD,self.bytes(OBJ,0xa30));self.write(NEW,self.bytes(OBJ,0xa30));self.store(OLD+0x91c,4,v[0]);self.store(NEW+0x91c,4,v[1]);self.inherited=v[2]
   result,n=self.invoke(0x1623f0,OBJ,NEW,OLD)
  else:raise AssertionError(op)
  return self.snapshot(result),n
