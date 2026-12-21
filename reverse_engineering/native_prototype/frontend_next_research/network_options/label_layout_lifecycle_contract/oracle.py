"""Original outer Label hooks and complete ordinary PFont layout chain."""
from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('label_layout_text_source',HERE.parent/'text_layout_contract/original.py');text=importlib.util.module_from_spec(spec);spec.loader.exec_module(text)
# The frozen module loads its own generic source module first; load this
# component's source under a separate identity, never replace frozen globals.
spec=importlib.util.spec_from_file_location('label_layout_extra_source',HERE/'source.py');extra=importlib.util.module_from_spec(spec);spec.loader.exec_module(extra)
OBJ=0x2550000;BASE=0x3000010;SIZE=0x3000020
class Oracle(text.Machine):
 def __init__(self,font):
  super().__init__(font);_,w,a,self.pins=extra.listing();self.words=dict(self.words);self.words.update(w);self.assembly=dict(self.assembly);self.assembly.update(a);self.setup();self.api=self.service;self.events=[];self.mutate=False
  self.store(0x1c4288,4,BASE);self.store(0x1c4294,4,SIZE)
 def service(self,address):
  if address==BASE:
   self.events.append([1,self.load(OBJ+0x98,4),self.load(OBJ+0x930,4),0]);self.store(OBJ+0x98,4,0)
   if self.mutate:self.store(OBJ+0x5a0,4,self.load(OBJ+0x5a0,4)-7);self.store(OBJ+0x5ac,4,self.load(OBJ+0x5ac,4)+24)
  elif address==SIZE:
   w,h=self.r[5]&0xffffffff,self.r[6]&0xffffffff;self.events.append([2,w,h,self.load(OBJ+0x918,4)]);self.store(OBJ+0x5ac,4,w);self.store(OBJ+0x5b0,4,h)
  else:raise AssertionError(('Unexpected original service',hex(address)))
 def label_call(self,entry,obj,body,cache,mutate=False,reset=True):
  if reset:self.setup()
  self.write(OBJ,obj);self.write(text.TEXT,body);self.mutate=mutate;self.events=[]
  for address,value in zip((0x50288c,text.STATE+0x58,0x502890,text.STATE+0x3c),cache[:4]):self.store(address,4,value)
  value,n=self.invoke(entry,OBJ)
  after=[self.load(a,4)for a in(0x50288c,text.STATE+0x58,0x502890,text.STATE+0x3c)]+cache[4:]
  return self.bytes(OBJ,len(obj)),after,[int(entry==0x15439c),value&0xffffffff if entry==0x15439c else 0],self.events,n
