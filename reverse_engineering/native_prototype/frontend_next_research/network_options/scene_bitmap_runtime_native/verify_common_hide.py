"""Execute the original complete helper-hide path over actual retained images.

Starting images come from a passive before/after observer. This proves the
integrated hide operation, not the original construction of those images.
Allocation/free and memcpy are explicit platform services; original property
dispatch, Button/Primitive/Core notification and virtual opacity execute.
"""
from pathlib import Path
import csv,hashlib,importlib.util,json,re,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def module(name,path):s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
original=module('common_live_original_properties',BASE/'widget_factory_contract/original_properties.py');elf=module('common_live_elf',BASE/'initial_input_contract/source_pin.py');raw=elf.original();extra={};pins={}
folders=('initial_input_contract/export_01','initial_input_contract/export_03','initial_screen/export_11','inherited_context_contract/export_02','inherited_context_contract/export_03','inherited_context_contract/export_05','button_visual_contract/export_01','initial_composition_contract/export_02')
for folder in folders:
 p=BASE/folder/'instructions.tsv';pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
 for row in csv.DictReader(p.read_text().splitlines(),delimiter='\t'):
  pc=int(row['address'],16);b=bytes.fromhex(row['bytes']);assert len(b)==4 and b==elf.raw(raw,pc,4);extra[pc]=int.from_bytes(b,'little')
classes=[int(x,16)for x in re.findall(r'^ \{0x([0-9a-f]+)u,',(BASE/'bitmap_factory_native/metadata.inc').read_text(),re.M)];assert len(classes)==9
def verify(font):
 before_path=HERE/'host'/f'bitmap_{font}.trace.bin.common_0.bin';after_path=before_path.with_name(before_path.name.replace('_0.bin','_1.bin'));before=before_path.read_bytes();after=after_path.read_bytes();h=struct.unpack_from('<12I',before);a=struct.unpack_from('<12I',after)
 assert h[:3]==(0x31484243,1,0)and a[:3]==(0x31484243,1,1)and h[3:]==a[3:]and h[4:6]==(9,73)
 used=h[3];prefix=48+9*336+44+208;assert len(before)==len(after)==prefix+used
 m=original.Machine();m.words.update(extra);m.words={pc:w for pc,w in m.words.items()if not any(lo<=pc<hi for lo,hi in((0x11b6f0,0x11b728),(0x11b728,0x11b760),(0x19fefc,0x1a0000)))}
 sorting=m.sorted_tables(0x1c6400)
 for i,cls in enumerate(classes):m.write(cls,before[48+i*336:48+(i+1)*336])
 m.write(0x502ed4,before[48+3024:48+3024+44]);m.write(h[10],before[48+3024+44:prefix]);m.store(0x5036f8,4,h[10]);m.store(0x5036fc,4,h[11]);m.write(0x1b8cf0,struct.pack('<4I',*h[6:10]));m.write(0x4000000,before[prefix:]);allocations=[];releases=[];live=False
 def service(pc):
  nonlocal live
  if pc==0x11b6f0:
   assert not live;size=m.r[4]&0xffffffff;assert size==0x1460;m.zero(0x5000000,size);m.r[2]=0x5000000;allocations.append(size);live=True
  elif pc==0x11b728:assert live and m.r[4]&0xffffffff==0x5000000;releases.append(0x5000000);live=False
  elif pc==0x19fefc:
   target,source,size=(m.r[i]&0xffffffff for i in(4,5,6));m.write(target,m.bytes(source,size));m.r[2]=target
  else:raise AssertionError(('Unmodelled integrated helper service',hex(pc)))
 m.api=service;_,steps=m.invoke(0x137358);assert not live and len(allocations)==len(releases)==2
 expected=b''.join(m.bytes(cls,336)for cls in classes)+m.bytes(0x502ed4,44)+m.bytes(h[10],208)+m.bytes(0x4000000,used);actual=after[48:]
 assert m.bytes(0x1b8cf0,16)==struct.pack('<4I',*h[6:10])and m.load(0x5036f8,4)==h[10]and m.load(0x5036fc,4)==h[11]
 if expected!=actual:
  (HERE/'host/common_hide_first_failure.expected.bin').write_bytes(expected);(HERE/'host/common_hide_first_failure.actual.bin').write_bytes(actual);raise AssertionError(dict(font=font,offset=next(i for i,(x,y)in enumerate(zip(expected,actual))if x!=y)))
 pins[str(before_path)]=hashlib.sha256(before).hexdigest();pins[str(after_path)]=hashlib.sha256(after).hexdigest()
 return dict(font=font,original_instructions=steps,sorting_instructions=sorting,compared_bytes=len(expected),real_widgets=73,allocations=allocations,releases=releases,visited_words=len(m.visited))
results=[verify(font)for font in('JAPANESE','EUROPEAN')]
for p in(Path(__file__),elf.ELF,HERE/'test_bitmap.cpp',HERE/'common_owner.cpp',BASE/'bitmap_factory_native/metadata.inc',BASE/'widget_factory_contract/original_properties.py',BASE/'initial_composition_contract/original_runner.py',BASE/'focus_navigation_contract/original.py',BASE/'initial_input_contract/original_integer.py'):pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
report=dict(status='passed',results=results,source_pins=pins,scope=__doc__);(HERE/'common_hide_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
