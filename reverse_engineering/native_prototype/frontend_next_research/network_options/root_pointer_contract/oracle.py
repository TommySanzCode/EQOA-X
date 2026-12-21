"""Complete original pointer producers; no queue helper service substitution."""
from pathlib import Path
import csv,hashlib,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
sys.path.insert(0,str(BASE/'cursor_routing_contract'))
from original import Machine as CursorMachine
from source_pin import elf,program

ROOT=0x60000;QUEUE=ROOT+0x9d0;CLOCK=0x502efc;PACKET=0x69000
OFFSETS=(0x998,0x99c,0x5ac,0x5b0,0x9a0,0x9a4,0x9c0,0x9c4,0x9c8,0x9cc,0x19b0,0x19b4)
QUEUE_OFFSETS=(0xfc8,0xfcc,0xfd0,0xfd4,0xfd8,0xfdc)
UNITS=(0x14f578,0x14f7ac,0x1515b0,0x1516fc,0x1517e0,0x151ee8)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

class Oracle(CursorMachine):
 data_words=None
 def __init__(self,values):
  if Oracle.data_words is None:
   data,words=program(UNITS)
   rows=list(csv.DictReader((HERE/'export_01/instructions.tsv').read_text().splitlines(),delimiter='\t'))
   for row in rows:
    at=int(row['address'],16);raw=bytes.fromhex(row['bytes'])
    if not 0x1518c4<=at<0x151944:raise ValueError('Unexpected exported instruction')
    if len(raw)!=4 or elf.raw(data,at,4)!=raw:raise ValueError('Original wheel instruction mismatch')
    words[at]=int.from_bytes(raw,'little')
   if len(rows)!=32:raise ValueError('Incomplete original wheel helper')
   Oracle.data_words=data,words
  data,words=Oracle.data_words
  super(CursorMachine,self).__init__(words);self.data=data;self.f=[0]*32
  for i in range(0x1a00):self.store(ROOT+i,1,(i*29+0xa5)&255)
  for off,v in zip(OFFSETS,values[:12]):self.store(ROOT+off,4,v)
  for i,v in enumerate(values[12:1012]):self.store(QUEUE+4*i,4,v)
  for off,v in zip(QUEUE_OFFSETS,values[1012:]):self.store(QUEUE+off,4,v)
  self.expected_initial=dict(self.memory)
 def snapshot(self):
  return [0,*[self.load(ROOT+off,4) for off in OFFSETS],*[self.load(QUEUE+4*i,4) for i in range(1000)],*[self.load(QUEUE+off,4) for off in QUEUE_OFFSETS]]
 def step(self,op):
  if op[0]==0:
   for i,v in enumerate(op[1:]):self.store(PACKET+4*i,4,v)
   self.invoke(0x14f578,ROOT,PACKET)
  elif op[0]==1:self.store(CLOCK,4,op[1]);self.invoke(0x14f7ac,ROOT)
  else:raise ValueError(op)
  # Require every source-owned byte outside the mapped state/FIFO to survive.
  allowed=set()
  for off in OFFSETS:allowed.update(range(ROOT+off,ROOT+off+4))
  allowed.update(range(QUEUE,QUEUE+4000))
  for off in QUEUE_OFFSETS:allowed.update(range(QUEUE+off,QUEUE+off+4))
  for at,v in self.expected_initial.items():
   if at not in allowed and self.load(at,1)!=v:raise AssertionError(('Unmapped write',hex(at)))
  return self.snapshot()
