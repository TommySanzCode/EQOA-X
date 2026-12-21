"""Original14f668 plus original pointer producers and finite FIFO pop.

Timers, callback lists, root virtual dispatch and redraw are explicit controlled
services. No original helper is replaced with native pointer/FIFO logic.
"""
from pathlib import Path
import importlib.util,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
sys.path.insert(0,str(BASE/'root_pointer_contract'))
spec=importlib.util.spec_from_file_location('root_events_pointer_oracle',BASE/'root_pointer_contract/oracle.py')
pointer=importlib.util.module_from_spec(spec);spec.loader.exec_module(pointer)
ROOT=pointer.ROOT;QUEUE=pointer.QUEUE;IDS=(0x65000,0x66000,0x67000)
ROOT_OFF=(0x5f8,0x5a0,0x5a4,0x5d4)
HOOK_OFF=(0x578,0x57c,0xc8)
VTABLE=0x6a000;DISPATCH=0x700100
def u(v):return v&0xffffffff
class Oracle(pointer.Oracle):
 def __init__(self,values,actions,result):
  super().__init__(values[:1018]);_,words=pointer.program((0x14f668,0x151c9c));self.words=dict(self.words);self.words.update(words)
  self.actions=actions;self.result=result;self.events=[];self.api=self.service
  for off,v in zip(ROOT_OFF,values[1018:1022]):self.store(ROOT+off,4,v)
  for i,id in enumerate(IDS):
   for off,v in zip(HOOK_OFF,values[1022+3*i:1025+3*i]):self.store(id+off,4,v)
  self.store(ROOT+0x4c,4,VTABLE);self.store(VTABLE+0xbc,4,DISPATCH)
 def qaddr(self,index):return QUEUE+4*index if index<1000 else QUEUE+pointer.QUEUE_OFFSETS[index-1000]
 def emit(self,kind,args):
  self.events.append([kind,*[u(v)for v in args],*[self.load(QUEUE+off,4)for off in pointer.QUEUE_OFFSETS[:3]]])
  for at,kind,a,b,c,d in self.actions:
   if at!=len(self.events):continue
   if kind==1:self.store(ROOT+ROOT_OFF[a],4,b)
   elif kind==2:self.store(self.qaddr(a),4,b)
   elif kind==3:self.store(IDS[a]+HOOK_OFF[b],4,c)
   elif kind==4:
    count=self.load(QUEUE+0xfd0,4)
    if count<100:
     tail=self.load(QUEUE+0xfcc,4);p=QUEUE+tail*40
     for off,val in ((0,(self.load(p,4)&0xffff0000)|(a&65535)),(32,b),(20,c),(24,d)):self.store(p+off,4,val)
     self.store(QUEUE+0xfd0,4,count+1);self.store(QUEUE+0xfcc,4,(tail+1)%100)
   elif kind==5:self.store(ROOT+pointer.OFFSETS[a],4,b)
   elif kind==6:self.result=a|(b<<32)
   else:raise ValueError(kind)
 def service(self,pc):
  r=self.r
  if pc==0x151bd8:self.emit(0,[u(r[4]),0,0,0,0,0])
  elif pc==0x14efd0:self.emit(1,[u(r[4]),u(r[5]),0,0,0,0])
  elif pc==0x151524:self.emit(2,[u(r[4]),u(r[5]),u(r[6]),0,0,0])
  elif pc==DISPATCH:
   p=u(r[5]);self.emit(3,[u(r[4]),self.load(p,2),u(r[6]),u(r[7]),(p-QUEUE)//40,self.load(p+32,4)]);r[2]=self.result&((1<<64)-1)
  elif pc==0x14c648:self.emit(4,[u(r[4]),0,0,0,0,0])
  else:raise AssertionError(('Unowned service',hex(pc)))
 def run_pump(self,clock):
  self.store(pointer.CLOCK,4,clock);self.invoke(0x14f668,ROOT)
  out=super().snapshot()[1:]
  out.extend(self.load(ROOT+off,4)for off in ROOT_OFF)
  for id in IDS:out.extend(self.load(id+off,4)for off in HOOK_OFF)
  out.append(len(self.events));out.extend(v for row in self.events for v in row)
  return out
