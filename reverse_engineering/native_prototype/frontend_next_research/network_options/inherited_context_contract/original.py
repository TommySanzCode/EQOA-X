"""Bounded original integer interpreter with read-only original data fallback."""
from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
from source_pin import BASE,program,elf
spec=importlib.util.spec_from_file_location('inherited_integer',BASE/'initial_input_contract/original_integer.py')
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
MASK=base.MASK;signed=base.signed
class Machine(base.Machine):
 def __init__(self,addresses=None):
  self.data,p=program(addresses);super().__init__(p);self.events=[]
 def load(self,a,n):
  a&=0xffffffff
  if all(a+i in self.memory for i in range(n)):return super().load(a,n)
  try:return int.from_bytes(elf.raw(self.data,a,n),'little')
  except ValueError:return super().load(a,n)
 def values(self,a,n):return[self.load(a+i*4,4)for i in range(n)]
 def setup(self,a,table,geometry=(0,0,0,0,0),parent=0):
  self.zero(a,0xa20);self.store(a+0x4c,4,table);self.store(a+0x50,4,parent)
  for off,v in zip((0x5a0,0x5a4,0x5ac,0x5b0,0x5d4),geometry):self.store(a+off,4,v)
 def table(self,a,composite=False,button=False):
  self.zero(a,0x150)
  for off,v in((0x84,0x14e194),(0x8c,0x14e218),(0x90,0x14e294),(0x94,0x14e2a8),(0x9c,0x14e2d0),(0x100,0x14d7c4),(0x104,0x14d7d4)):
   self.store(a+off,4,v)
  if composite:
   self.store(a,4,0x1c2bb0)
   for off,v in((0x100,0x14ff34),(0x124,0x150a60),(0x128,0x150ba0),(0x12c,0x150900),(0x130,0x150930)):self.store(a+off,4,v)
  if button:self.store(a+0x100,4,0x162ac8)
 def children(self,a,items):
  head=a+0x840;self.store(a+0x854,4,len(items));self.store(head+8,4,items[0][0]if items else head)
  for i,(node,widget,active)in enumerate(items):
   self.zero(node,0x20);self.store(node,4,active);self.store(node+0x10,4,widget)
   self.store(node+8,4,items[i+1][0]if i+1<len(items)else head)
