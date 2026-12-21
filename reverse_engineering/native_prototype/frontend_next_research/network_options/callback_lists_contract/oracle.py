"""Exact original list words with explicit allocation/free/call resources."""
from pathlib import Path
import csv,hashlib,importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('callback_integer',BASE/'initial_input_contract/original_integer.py');integer=importlib.util.module_from_spec(spec);spec.loader.exec_module(integer)
spec=importlib.util.spec_from_file_location('callback_elf',BASE/'initial_input_contract/source_pin.py');elf=importlib.util.module_from_spec(spec);spec.loader.exec_module(elf)
NODE_COUNT=32;NODE_BASE=0x60000;HEADS=0x70000;FUNCTION=0x710000;IDS=[NODE_BASE+i*64 for i in range(NODE_COUNT)]
FOLDERS={0x15140c:BASE/'widget_factory_contract/export_02',0x151464:HERE/'export_01',0x1514a4:BASE/'background_widget_contract/export_02',0x1514d0:BASE/'background_widget_contract/export_02',0x151524:BASE/'cursor_routing_contract/export_02'}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def source():
 data=elf.original();words={};pins={str(elf.ELF):sha(elf.ELF)}
 for address,folder in FOLDERS.items():
  entries={int(r['address'],16) for r in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t')};active=False;found=0
  for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
   at=int(row['address'],16)
   if at in entries:active=at==address
   if active:
    raw=bytes.fromhex(row['bytes'])
    if len(raw)!=4 or elf.raw(data,at,4)!=raw:raise ValueError('Original source mismatch')
    words[at]=int.from_bytes(raw,'little');found+=1
  if not found:raise ValueError('Missing routine')
  for name in ('functions.tsv','instructions.tsv'):pins[str(folder/name)]=sha(folder/name)
 return words,pins

class Oracle(integer.Machine):
 PROGRAM=None
 def __init__(self):
  if Oracle.PROGRAM is None:Oracle.PROGRAM=source()[0]
  super().__init__(Oracle.PROGRAM);self.api=self.service;self.events=[];self.calls=0;self.instructions=0;self.allocate_id=0;self.mutation=None;self.nested=None;self.result=0x12345678
  for i,id in enumerate(IDS):
   for word in range(8):self.store(id+word*4,4,(0xa5317900+i*89+word*17)&0xffffffff)
  self.zero(HEADS,64*4)
 def run_entry(self,address,*args):
  value,steps=self.invoke(address,*args);self.instructions+=steps;return value
 def service(self,address):
  if address==0x11b6f0:self.events.append([2,self.r[4],self.allocate_id,0,0,0]);self.r[2]=self.allocate_id
  elif address==0x11b728:self.events.append([3,self.r[4]&0xffffffff,0,0,0,0]);self.mutate()
  elif FUNCTION<=address<FUNCTION+256:
   data=self.r[5];self.events.append([1,address,self.r[4]&0xffffffff,data&0xffffffff,data>>32,self.r[6]&0xffffffff]);self.calls+=1;self.mutate()
   if self.nested and self.calls==self.nested[0]:
    # Real nested original invocation on a deeper source stack, preserving the
    # caller registers and its existing stack; no fake callback ordering.
    saved=self.r[:];saved_steps=self.steps;sp=self.r[29]-0x100
    self.r[29]=sp;self.r[31]=0xfffffffc;self.r[4:7]=self.nested[1:];self.steps=0
    self.run(0x151524);self.instructions+=self.steps;self.r=saved;self.steps=saved_steps
  else:raise AssertionError(('Unmodeled resource',hex(address)))
 def mutate(self):
  if self.mutation and len(self.events)==self.mutation[0]:self.store(self.mutation[1],4,self.mutation[2])
 def snapshot(self):
  return [0,self.result,*[self.load(id+4*i,4) for id in IDS for i in range(8)],*[self.load(HEADS+4*i,4) for i in range(64)],len(self.events),*[v for e in self.events for v in e]]
 def command(self,line):
  op,*v=line.split();v=list(map(int,v))
  if op=='W':self.store(v[0]+4*v[1],4,v[2])
  elif op=='H':self.store(HEADS+4*v[0],4,v[1])
  elif op=='M':self.mutation=v
  elif op=='N':self.nested=v
  elif op=='P':self.allocate_id=v[3];self.result=self.run_entry(0x15140c,*v[:3])&0xffffffff;return self.snapshot()
  elif op=='I':self.run_entry(0x151524,*v);return self.snapshot()
  elif op=='D':self.run_entry(0x151464,*v);return self.snapshot()
  elif op in ('C','X'):self.run_entry(0x1514a4 if op=='C' else 0x1514d0,HEADS,v[0]);return self.snapshot()
  else:raise ValueError(op)
