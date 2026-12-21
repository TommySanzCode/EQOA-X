"""Original timer integer instructions with actual resource/callback boundaries."""
from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('timer_integer',HERE.parent/'initial_input_contract/original_integer.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
from source import listing,offset
MASK=(1<<64)-1;QUEUE=0x2100000;FIRST=0x2200000;COUNT=12;CLOCK=0x502efc;BALANCE=0x10bde70;ALLOC=0x30000010;FREE=0x30000020
class Machine(base.Machine):
 def __init__(self):
  self.data,words,_,_=listing();super().__init__({a:w for a,w in words.items()if a<0x1acc20});self.api=self.service
  self.zero(QUEUE,0x1000);self.zero(0x60000,0x20000);self.zero(FIRST,COUNT*32);self.zero(CLOCK,4);self.zero(BALANCE,4)
  self.store(0x10bde5c,4,ALLOC);self.store(0x10bde68,4,FREE);self.live=[False]*COUNT;self.trace=[];self.clocks=[];self.cursor=0;self.actions=[]
 def load(self,a,n):
  a&=0xffffffff
  if all(a+i in self.memory for i in range(n)):return super().load(a,n)
  at=offset(self.data,a,n);return int.from_bytes(self.data[at:at+n],'little')
 def plain(self,w):
  if w>>26==0x23:
   rs=w>>21&31;address=(self.r[rs]+base.signed(w&65535,16))&0xffffffff
   if address==CLOCK:
    if self.cursor<len(self.clocks):self.store(CLOCK,4,self.clocks[self.cursor]);self.cursor+=1
    self.trace.extend([1,self.load(CLOCK,4)])
  super().plain(w)
 def nested(self,address,*args):
  regs=self.r[:];pc=self.pc
  self.r[29]=(self.r[29]-0x1000)&0xffffffff;self.r[31]=0xfffffffc
  for i,v in enumerate(args):self.r[4+i]=v&MASK
  self.run(address);result=self.r[2];self.r=regs;self.pc=pc;return result
 def service(self,address):
  r=self.r
  if address==ALLOC:
   assert r[4]==32
   index=next((i for i,v in enumerate(self.live)if not v),None);result=0 if index is None else FIRST+index*32
   if index is not None:self.live[index]=True
   self.trace.extend([2,32,result]);r[2]=result
  elif address==FREE:
   ident=r[4]&0xffffffff;index=(ident-FIRST)//32;assert 0<=index<COUNT and self.live[index];self.live[index]=False;self.trace.extend([3,ident])
  elif address==0x1acc20:assert r[4]==0x4fcda8;self.trace.extend([4,0x4fcda8])
  elif 0x31000000<=address<0x32000000:
   self.trace.extend([5,address,r[4],r[5],r[6]])
   actions=[a for a in self.actions if a[0]==address];self.actions=[a for a in self.actions if a[0]!=address]
   for _,kind,x,y,z in actions:
    if kind==1:self.store(CLOCK,4,x)
    elif kind==2:self.trace.extend([6,self.nested(0x151b00,QUEUE,x,0x81234567,z,y)])
    elif kind==3:self.nested(0x151b6c,QUEUE,x)
    elif kind==4:self.store(x+28,4,y)
    elif kind==5:self.store(x,8,y)
    elif kind==6:self.store(QUEUE+0xfc0,8,x)
    else:raise AssertionError(kind)
  else:raise AssertionError(('Unknown service',hex(address)))
 def snapshot(self,result):
  out=[result&0xffffffff,self.load(QUEUE+0xfbc,4),self.load(QUEUE+0xfc0,8),self.load(CLOCK,4),self.cursor,self.load(BALANCE,4)]
  for i in range(COUNT):out.extend([int(self.live[i]),*[self.load(FIRST+i*32+j*4,4)for j in range(8)]])
  out.extend([len(self.trace),*self.trace]);return out
 def command(self,line):
  op,*args=line.split();v=list(map(int,args));self.trace=[]
  if op=='N':
   i=v[0];self.live[i]=bool(v[1]);assert len(v)==10
   for j,w in enumerate(v[2:]):self.store(FIRST+i*32+j*4,4,w)
   return
  if op=='S':self.store(QUEUE+0xfbc,4,v[0]);self.store(QUEUE+0xfc0,8,v[1]);self.store(CLOCK,4,v[2]);return
  if op=='K':self.store(CLOCK,4,v[0]);return
  if op=='B':self.clocks=v;self.cursor=0;return
  if op=='P':assert len(v)==5;self.actions.append(v);return
  if op=='A':result,n=self.invoke(0x151b00,QUEUE,v[0],v[1],v[2],v[3])
  elif op=='C':result,n=self.invoke(0x151b6c,QUEUE,v[0]);result=0
  elif op=='T':result,n=self.invoke(0x151bd8,QUEUE);result=0
  else:raise AssertionError(op)
  return self.snapshot(result),n
