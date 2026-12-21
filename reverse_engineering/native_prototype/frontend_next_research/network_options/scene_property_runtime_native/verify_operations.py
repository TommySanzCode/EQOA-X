"""Compare actual owner operations with pinned original R5900 instruction execution.

The initialized native objects/classes are explicit starting inputs. Allocation,
memcpy, bsearch and strlen are declared platform/libc services. This does not
prove original construction, allocation addresses, rendering, or PS2 timing.
"""
from pathlib import Path
import csv,hashlib,importlib.util,json,re,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host'
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
original=module('scene_owner_original_properties',BASE/'widget_factory_contract/original_properties.py')
elf=module('scene_owner_elf',BASE/'initial_input_contract/source_pin.py');raw=elf.original()
classes=[int(x,16)for x in re.findall(r'^ \{0x([0-9a-f]+)u,', (BASE/'root_class_native/metadata.inc').read_text(),re.M)]
assert len(classes)==8
extra={};pins={}
for folder in ('initial_screen/export_11','inherited_context_contract/export_02','initial_composition_contract/export_08'):
 path=BASE/folder/'instructions.tsv';pins[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
 for row in csv.DictReader(path.read_text().splitlines(),delimiter='\t'):
  a=int(row['address'],16);b=bytes.fromhex(row['bytes']);assert len(b)==4 and b==elf.raw(raw,a,4)
  extra[a]=int.from_bytes(b,'little')
lifecycle=module('scene_owner_original_lifecycle',BASE/'widget_property_lifecycle_contract/source.py');_,lifecycle_words,lifecycle_pins,_=lifecycle.listing();extra.update(lifecycle_words);pins.update(lifecycle_pins)
prefix=8*84*4+11*4+208
def verify(path):
 data=path.read_bytes();op,obj,a,b,lo,hi,used,after_used,low,high,status,registrations,index_id,context=struct.unpack_from('<14I',data)
 assert status==0 and len(data)==56+2*(prefix+after_used)
 before=data[56:56+prefix+after_used];after=data[56+prefix+after_used:]
 m=original.Machine();m.words.update(extra)
 for start,end in ((0x11b6f0,0x11b728),(0x11b728,0x11b760),(0x19fefc,0x1a0000),(0x19f108,0x19f200),(0x1a1954,0x1a1a00)):
  m.words={pc:w for pc,w in m.words.items()if not start<=pc<end}
 # Property-table sorting is original execution, before installing the retained
 # initialized class images (whose inherited methods differ from raw ELF data).
 sort_steps=m.sorted_tables(0x1c2d08)+m.sorted_tables(0x1c6400)
 for i,cls in enumerate(classes):m.write(cls,before[i*336:(i+1)*336])
 m.write(0x502ed4,before[2688:2732]);m.write(index_id,before[2732:2940]);m.store(0x5036f8,4,index_id);m.store(0x5036fc,4,context);m.write(0x4000000,before[prefix:])
 allocations=[];releases=[];services=[]
 def service(pc):
  services.append(pc)
  if pc==0x11b6f0:
   size=m.r[4]&0xffffffff
   if op==0:address=0x5000000;assert not allocations
   else:address=0x4000000+used+len(allocations)*32;assert size==32
   m.zero(address,size);allocations.append((address,size));m.r[2]=address
  elif pc==0x11b728:
   address=m.r[4]&0xffffffff;assert op==0 and allocations and address==allocations[0][0];releases.append(address)
  elif pc==0x19fefc:
   destination,source,n=(m.r[i]&0xffffffff for i in(4,5,6));m.write(destination,m.bytes(source,n));m.r[2]=destination
  elif pc==0x19f108:
   key,table,n,size,compare=(m.r[i]&0xffffffff for i in range(4,9));assert size==20 and compare==0x152668
   wanted=m.load(key,4);matches=[table+i*20 for i in range(n)if m.load(table+i*20,4)==wanted];assert len(matches)<=1;m.r[2]=matches[0]if matches else 0
  elif pc==0x1a1954:
   address=m.r[4]&0xffffffff;n=0
   while m.load(address+n,1):n+=1;assert n<65536
   m.r[2]=n
  else:raise AssertionError(('Unmodelled original service',hex(pc)))
 m.api=service
 if op==0:
  m.write(0x2700000,struct.pack('<IIQ',a,0,b));result,steps=m.invoke(0x14c93c,obj,0x2700000,1)
 elif op==1:result,steps=m.invoke(0x14ca54,obj,a,b,lo|(hi<<32))
 elif op==2:result,steps=m.invoke(0x10db58,obj,a)
 else:raise AssertionError(op)
 if op!=2:assert result==low|(high<<32),(path.name,hex(result),low,high)
 assert m.load(0x5036f8,4)==index_id and m.load(0x5036fc,4)==context
 expected=b''.join(m.bytes(cls,336)for cls in classes)+m.bytes(0x502ed4,44)+m.bytes(index_id,208)+m.bytes(0x4000000,after_used)
 if expected!=after:
  (HOST/'owner_operation_first_failure.expected.bin').write_bytes(expected);(HOST/'owner_operation_first_failure.actual.bin').write_bytes(after)
  raise AssertionError(dict(file=path.name,offset=next(i for i,(x,y)in enumerate(zip(expected,after))if x!=y),bytes=len(after)))
 if op==0:assert len(allocations)==len(releases)==1 and used==after_used
 else:assert after_used-used==len(allocations)*32
 return dict(file=path.name,operation=op,instructions=steps,sort_instructions=sort_steps,compared_bytes=len(after),allocations=allocations,releases=releases,services=services,visited=sorted(m.visited))
results=[verify(HOST/f'operations_{font}_{i}.bin')for font in('JAPANESE','EUROPEAN')for i in range(5)]
inputs=[Path(__file__),elf.ELF,BASE/'widget_factory_contract/original_properties.py',BASE/'initial_composition_contract/original_runner.py',HERE/'regression_root_scene_operations_boundaries_fixture_verification.json']
pins.update({str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in inputs})
report=dict(status='passed',results=results,source_pins=pins,scope=__doc__)
(HERE/'original_operations_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(dict(status='passed',cases=len(results),instructions=sum(r['instructions']for r in results),compared_bytes=sum(r['compared_bytes']for r in results))))
