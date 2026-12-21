"""Compare full executed original constructor service/property prefix."""
from pathlib import Path
import hashlib,importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host'
spec=importlib.util.spec_from_file_location('retained_scene_prefix_original',BASE/'scene_construction_contract/original.py');source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source);source.ROOT=0x4000000
class Boundary(Exception):pass
def verify(path):
 raw=path.read_bytes();status,entry,count,objects,links,strings,properties=struct.unpack_from('<7I',raw);assert(status,entry,count,objects,links,strings)==(4,0x14c93c,21,14,9,4)
 assert len(raw)==28+count*36+properties*32
 got_events=[struct.unpack_from('<9I',raw,28+i*36)for i in range(count)];got_properties=raw[28+count*36:]
 identifiers=[e[5]for e in got_events if e[0]==0];assert len(identifiers)==9 and len(set(identifiers))==9
 m=source.Machine();events=[];props=[];create=0;dict_steps=0
 def service(pc):
  nonlocal create,dict_steps
  op=0 if pc in(0x1513b4,0x161d24,0x166958)else{0x11b760:1,0x14b1a8:2,0x14cfb8:3,0x14c93c:4}[pc]
  row=[op,0,0,0,0,0,1,len(props),0]
  if op==0:
   row[2:5]=[pc,m.r[4]&0xffffffff,m.r[5]&0xffffffff];values=m.props(m.r[6],m.r[7]);row[8]=len(values)
   for key,value in values:
    color=key in source.COLORS;props.append(struct.pack('<IIQ',key,int(color),0 if color else value)+ (m.bytes(value,16)if color else bytes(16)))
   assert create<len(identifiers);row[5]=identifiers[create];create+=1;m.r[2]=row[5]
  elif op==1:
   key=m.r[4]&0xffffffff;row[2]=key;d=source.Parent(include=());data=source.get(d.data,0x11b760,24);d.words=dict(zip(range(0x11b760,0x11b778,4),struct.unpack('<6I',data)));d.store(0x50294c,4,0x4c6aa0)
   result,steps=d.invoke(0x11b760,key);dict_steps+=steps;row[5]=result&0xffffffff;m.r[2]=row[5]
  else:
   row[1]=m.r[4]&0xffffffff
   if op==4:
    values=m.props(m.r[5],m.r[6]);row[8]=len(values)
    for key,value in values:
     color=key in source.COLORS;props.append(struct.pack('<IIQ',key,int(color),0 if color else value)+(m.bytes(value,16)if color else bytes(16)))
    row[6]=0
  events.append(tuple(row))
  if op==4:raise Boundary()
 m.api=service
 try:m.build()
 except Boundary:pass
 else:raise AssertionError('Original constructor did not reach declared boundary')
 want_properties=b''.join(props);want_events=b''.join(struct.pack('<9I',*e)for e in events);expected=want_events+want_properties;actual=raw[28:]
 if expected!=actual:
  (HOST/'scene_prefix_first_failure.expected.bin').write_bytes(expected);(HOST/'scene_prefix_first_failure.actual.bin').write_bytes(actual)
  detail=dict(file=str(path),offset=next((i for i,(a,b)in enumerate(zip(expected,actual))if a!=b),min(len(actual),len(expected))),expected_bytes=len(expected),actual_bytes=len(actual));(HOST/'scene_prefix_first_failure.json').write_text(json.dumps(detail,indent=2));raise AssertionError(detail)
 (HOST/(path.stem+'.original_expected.bin')).write_bytes(expected)
 return dict(file=path.name,events=len(events),property_records=len(props),original_instructions=m.steps+dict_steps,compared_bytes=len(expected),native_allocation_id_inputs=identifiers)
paths=[HOST/f'scene_{n}.trace.bin'for n in('JAPANESE','EUROPEAN')];results=[verify(p)for p in paths];sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
inputs=paths+[Path(__file__),BASE/'scene_construction_contract/original.py',BASE/'initial_composition_contract/original_runner.py',BASE/'scene_construction_native/handoff.json',BASE/'initial_input_contract/export_01/instructions.tsv',HERE/'scene_owner.hpp',HERE/'scene_owner.cpp',HERE/'scene_verification.json']
report=dict(status='passed',results=results,scope='Complete original136458 wrapper sequence, all property values/colors and original11b760 dictionary execution through the first14c93c boundary. Native allocator handles are supplied as explicit original resource inputs. Initial objects are not claimed to have been created by the original in this sequence test.',inputs={str(p):sha(p)for p in inputs})
(HERE/'scene_prefix_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='inputs'},indent=2))
