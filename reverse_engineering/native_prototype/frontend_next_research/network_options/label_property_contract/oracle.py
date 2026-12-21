"""Original1547b4 with real string/ellipsis paths and explicit inherited hook."""
from pathlib import Path
import csv,importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('property_label_base',BASE/'label_lifecycle_contract/oracle.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
OBJ=base.OBJ;DESIRED=0x25a0000;PREVIOUS=0x25b0000;INHERITED=0x3000400
def extra(data):
 from source_pin import offset
 words={};assembly={};pins={}
 for folder,entries in((BASE/'label_layout_lifecycle_contract/export_01',{0x1547b4,0x14b778}),(BASE/'initial_composition_contract/export_02',{0x19fe68})):
  functions={int(r['address'],16)for r in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t')};active=False
  for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
   address=int(row['address'],16)
   if address in functions:active=address in entries
   if active:
    raw=bytes.fromhex(row['bytes']);at=offset(data,address,4);assert len(raw)==4 and data[at:at+4]==raw
    words[address]=int.from_bytes(raw,'little');assembly[words[address]]=row['assembly'].lstrip('_')
  for name in('functions.tsv','instructions.tsv'):pins[str(folder/name)]=base.sha(folder/name)
 return words,assembly,pins
class Oracle(base.Oracle):
 def __init__(self,font):
  super().__init__(font);words,assembly,pins=extra(self.data);self.words.update(words);self.assembly.update(assembly);self.pins.update(pins)
  for addr in(DESIRED,PREVIOUS):self.write(addr,self.bytes(OBJ,2528))
  self.store(0x1c42d0,4,INHERITED);self.inherited_result=0x8123456789abcdef;self.desired=DESIRED;self.previous=PREVIOUS
 def service(self,address):
  if address==INHERITED:
   self.events.append([6,self.r[4]&0xffffffff,self.r[5]&0xffffffff,self.r[6]&0xffffffff]);self.r[2]=self.inherited_result;self.mutate()
  else:super().service(address)
 def run_property(self):
  result,instructions=self.invoke(0x1547b4,OBJ,self.desired,self.previous)
  extra=self.bytes(DESIRED,2528)+self.bytes(PREVIOUS,2528)
  snapshot=self.snapshot()+[int.from_bytes(extra[i:i+4],'little')for i in range(0,len(extra),4)]+[result&0xffffffff,(result>>32)&0xffffffff]
  return snapshot,instructions
