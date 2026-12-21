"""Exact remaining scalar factory hooks, with explicit packet/method bodies."""
from pathlib import Path
import csv,importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('hooks_callbacks',BASE/'callback_lists_contract/oracle.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
OBJ=0x2500000;SIZE=2608;CLASSES=(0x800000,0x800200);METHODS=(0x710100,0x710140,0x710180,0x7101c0);WIDTH=0x502f10;HEIGHT=0x502f14
def source():
 words,pins=base.source();data=base.elf.original()
 for folder,entries in((BASE/'widget_factory_contract/export_03',{0x14d344,0x161d94}),(BASE/'factory_lifecycle_contract/export_01',{0x14d36c,0x14fc5c}),(BASE/'hierarchy_links_contract/export_01',{0x152678})):
  funcs={int(r['address'],16)for r in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t')};active=False
  for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
   a=int(row['address'],16)
   if a in funcs:active=a in entries
   if active:
    raw=bytes.fromhex(row['bytes']);assert len(raw)==4 and base.elf.raw(data,a,4)==raw;words[a]=int.from_bytes(raw,'little')
  for name in('functions.tsv','instructions.tsv'):pins[str(folder/name)]=base.sha(folder/name)
 return words,pins
class Oracle(base.Oracle):
 PROGRAM_EXTRA=None
 def __init__(self):
  super().__init__()
  if Oracle.PROGRAM_EXTRA is None:Oracle.PROGRAM_EXTRA=source()
  self.words=Oracle.PROGRAM_EXTRA[0];self.pins=Oracle.PROGRAM_EXTRA[1]
  for i in range(SIZE):self.store(OBJ+i,1,(i*29+0xa5)&255)
  for j,addr in enumerate(CLASSES):
   for i in range(80):self.store(addr+4*i,4,0x3a5f0700+j*43+i*79)
   self.store(addr+0x130,4,METHODS[j*2]);self.store(addr+0x12c,4,METHODS[j*2+1])
  self.store(OBJ+0x4c,4,CLASSES[0]);self.store(OBJ+0x568,4,0);self.store(WIDTH,4,640);self.store(HEIGHT,4,448)
 def service(self,address):
  if address==0x150200:
   self.events.append([2,address,self.r[4]&0xffffffff,0,0,0]);self.store((self.r[4]&0xffffffff)+0x634,4,0xabcdef01);self.mutate()
  elif address in METHODS:self.events.append([3,address,self.r[4]&0xffffffff,0,0,0]);self.mutate()
  elif base.FUNCTION<=address<base.FUNCTION+256:
   value=self.r[5];self.events.append([1,address,self.r[4]&0xffffffff,value&0xffffffff,value>>32,self.load(self.r[6]&0xffffffff,4)]);self.mutate()
  else:raise AssertionError(('Unknown hook service',hex(address)))
 def snapshot(self):
  spans=[(OBJ,SIZE)]+[(p,320)for p in CLASSES]+[(WIDTH,8)]+[(p,32)for p in base.IDS]
  return [self.load(a+i,4)for a,n in spans for i in range(0,n,4)]+[len(self.events)]+[v for row in self.events for v in row]
 def run_hook(self,entry):
  _,n=self.invoke(entry,OBJ);return self.snapshot(),n
