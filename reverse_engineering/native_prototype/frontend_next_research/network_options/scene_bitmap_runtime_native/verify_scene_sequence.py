"""Execute the original scene constructor up to its declared common-helper boundary."""
from pathlib import Path
import hashlib,importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host'
spec=importlib.util.spec_from_file_location('scene_property_sequence_original',BASE/'scene_construction_contract/original.py');source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source);source.ROOT=0x4000000
class Boundary(Exception):pass
def verify(path):
 raw=path.read_bytes();status,entry,count,objects,links,strings,properties=struct.unpack_from('<7I',raw)
 assert(status,entry,count,objects,links,strings)==(0,0,120,73,48,24)
 assert len(raw)==28+count*36+properties*32
 got=[struct.unpack_from('<9I',raw,28+i*36)for i in range(count)]
 identifiers=[e[5]for e in got if e[0]==0];assert len(identifiers)==44 and len(set(identifiers))==44
 m=source.Machine();events=[];props=[];create=0;dictionary_steps=0
 def add_properties(values):
  for key,value in values:
   color=key in source.COLORS;props.append(struct.pack('<IIQ',key,int(color),0 if color else value)+(m.bytes(value,16)if color else bytes(16)))
 def service(pc):
  nonlocal create,dictionary_steps
  op=0 if pc in(0x1513b4,0x161d24,0x166958)else{0x11b760:1,0x14b1a8:2,0x14cfb8:3,0x14c93c:4,0x14ca54:5,0x10db58:6,0x137358:7}[pc]
  row=[op,0,0,0,0,0,1,len(props),0]
  if op==0:
   row[2:5]=[pc,m.r[4]&0xffffffff,m.r[5]&0xffffffff];values=m.props(m.r[6],m.r[7]);row[8]=len(values);add_properties(values)
   assert create<len(identifiers);row[5]=identifiers[create];create+=1;m.r[2]=row[5]
  elif op==1:
   key=m.r[4]&0xffffffff;row[2]=key;d=source.Parent(include=());data=source.get(d.data,0x11b760,24);d.words=dict(zip(range(0x11b760,0x11b778,4),struct.unpack('<6I',data)));d.store(0x50294c,4,0x4c6aa0)
   result,steps=d.invoke(0x11b760,key);dictionary_steps+=steps;row[5]=result&0xffffffff;m.r[2]=row[5]
  else:
   row[1]=m.r[4]&0xffffffff if op!=7 else 0
   if op==4:
    values=m.props(m.r[5],m.r[6]);row[8]=len(values);add_properties(values);row[5]=1;m.r[2]=1
   elif op==5:row[2:6]=[m.r[5]&0xffffffff,m.r[6]&0xffffffff,m.r[7]&0xffffffff,1];m.r[2]=1
   elif op==6:row[2]=m.r[5]&0xffffffff
   elif op==7:row[6]=1
  events.append(tuple(row))
  if op==7:raise Boundary()
 m.api=service
 try:m.build()
 except Boundary:pass
 else:raise AssertionError('Original constructor did not reach declared boundary')
 expected=b''.join(struct.pack('<9I',*e)for e in events)+b''.join(props);actual=raw[28:]
 if expected!=actual:
  (HOST/'scene_sequence_first_failure.expected.bin').write_bytes(expected);(HOST/'scene_sequence_first_failure.actual.bin').write_bytes(actual)
  raise AssertionError(dict(file=str(path),offset=next((i for i,(a,b)in enumerate(zip(expected,actual))if a!=b),min(len(actual),len(expected))),expected_bytes=len(expected),actual_bytes=len(actual)))
 (HOST/(path.stem+'.original_sequence.bin')).write_bytes(expected)
 return dict(file=path.name,events=len(events),property_records=len(props),original_instructions=m.steps+dictionary_steps,compared_bytes=len(expected),native_allocation_id_inputs=identifiers)
results=[verify(HOST/f'bitmap_{n}.trace.bin')for n in('JAPANESE','EUROPEAN')]
inputs=[Path(__file__),BASE/'scene_construction_contract/original.py',BASE/'initial_composition_contract/original_runner.py',BASE/'scene_construction_native/handoff.json',BASE/'initial_input_contract/export_01/instructions.tsv',HERE/'scene_owner.cpp',HERE/'regression_root_scene_bitmap_boundaries_complete_verification.json']
report=dict(status='passed',results=results,scope='Original136458 and nested wrapper service/property sequence including final137358. Creation handles and successful property/registration results are explicit service inputs; separate operation comparisons verify those operations. The integrated common-helper operation executes original instructions in common_hide_verification.json. This service-sequence test does not prove complete startup, drawing, input or PS2-runtime equivalence.',inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in inputs})
(HERE/'scene_sequence_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in report.items()if k!='inputs'},indent=2))
