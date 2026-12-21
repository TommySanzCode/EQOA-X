"""Execute generic factory words with explicit class-resource/body services."""
from pathlib import Path
import importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result);return result
source=module('lifecycle_source',HERE/'source.py')
parent=module('lifecycle_property_machine',BASE/'widget_factory_contract/original_properties.py')
CLASSES=json.loads((HERE/'source_evidence.json').read_text())['classes'];CAT={r['id']:r for r in CLASSES}
START=0x3000000;NAME=0x2800001;PROPS=0x2700000;INDIRECT=0x2900000;PARENT=0x2f00000
class Machine(parent.Machine):
 def __init__(self):
  super().__init__();all_words=source.listing()[0]
  hooks={r[k] for r in CLASSES for k in ('pre_hook','middle_hook','post_hook') if r[k]}
  # Exact hook extents are exported word addresses grouped by function entry.
  import csv
  omit={0x11b6f0,0x11b728,0x14d314,0x1acc20,*hooks};ranges=[]
  for folder in [*(BASE/'widget_factory_contract').glob('export_[0-9][0-9]'),*HERE.glob('export_[0-9][0-9]')]:
   entries={int(r['address'],16) for r in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t')};key=None;group={}
   for row in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
    address=int(row['address'],16)
    if address in entries:key=address
    group.setdefault(key,[]).append(address)
   for key,addresses in group.items():
    if key in omit:ranges.extend(addresses)
  self.words={a:w for a,w in all_words.items() if a not in set(ranges)}
  self.hooks=hooks;self.api=self.service;self.events=[];self.owned=[];self.fail_allocate=False;self.next_object=START;self.old_parent=0
  for c in CLASSES:self.write(c['id'],bytes.fromhex(c['raw_hex']))
  self.write(PARENT,bytes([0x74])*2272);self.store(PARENT+0x4c,4,0x1c2d08)
 def service(self,address):
  args=[self.r[i]&0xffffffff for i in range(4,9)]
  if address==0x14d314:self.events.append(['resource',address]);return
  if address==0x11b6f0:
   size=args[0];self.events.append(['allocate',size])
   if self.fail_allocate:self.r[2]=0;return
   where=self.next_object;self.next_object+=(size+255)&~255;self.write(where,bytes((i*29+0xa5)&255 for i in range(size)));self.owned.append((where,size));self.r[2]=where;return
  if address in self.hooks:
   obj,parent_id,props,count=args[:4]
   self.events.append(['hook',address,obj,parent_id,self.load(obj+8,4),self.load(obj+0x5ac,4),count])
   # Controlled hook service changes shared-property fields so the generic
   # per-class defaults/request interleaving is observable. This is not the
   # actual concrete widget constructor and is not reported as one.
   self.store(obj+8,4,address)
   self.store(obj+0x5ac,4,address)
   if address==0x14d3a4:self.store(obj+0x50,4,self.old_parent)
   return
  if address in (0x150bf0,0x14d73c,0x14d734,0x150c98):self.events.append(['attach',address,*args[:2],self.load(args[1]+0x50,4)]);return
  if address==0x1acc20:self.events.append(['allocation_error',args[0]]);return
  raise AssertionError(('Unimplemented lifecycle service',hex(address),args))
 def construct(self,class_id,values,name=b'name\0',parent_id=0,fail_allocate=False):
  self.events=[];self.fail_allocate=fail_allocate;self.write(NAME,(b'\0' if name is None else name)+b'\0'*80)
  for i,(key,value) in enumerate(values):
   if isinstance(value,bytes):self.write(INDIRECT+i*32,value);value=INDIRECT+i*32
   self.write(PROPS+i*16,struct.pack('<IIQ',key,0xa5a5a5a5,value&0xffffffffffffffff))
  # Make attachment itself a controlled service while retaining the exact
  # original parent pointer store and virtual callback selection in14c3b8.
  saved={}
  for a in (0x150bf0,0x14d73c,0x14d734,0x150c98):
   if a in self.words:saved[a]=self.words.pop(a)
  result,instructions=self.invoke(0x14b32c,class_id,parent_id,0 if name is None else NAME,PROPS,len(values))
  self.words.update(saved)
  return dict(result=result&0xffffffff,instructions=instructions,events=self.events,object_hex=self.bytes(result,CAT[class_id]['object_bytes']).hex() if result else None,classes=[dict(id=c['id'],hex=self.bytes(c['id'],0x140).hex()) for c in CLASSES])
def main():
 m=Machine();records=[]
 for c in CLASSES:
  row=m.construct(c['id'],[(8,17),(9,35),(13,92),(0x12,bytes(range(16)))],parent_id=0);records.append(dict(class_id=c['id'],**row))
 (HERE/'factory_probe.json').write_text(json.dumps(records,indent=2)+'\n');print(json.dumps(dict(classes=len(records),instructions=sum(r['instructions'] for r in records),events=sum(len(r['events']) for r in records))))
if __name__=='__main__':main()
