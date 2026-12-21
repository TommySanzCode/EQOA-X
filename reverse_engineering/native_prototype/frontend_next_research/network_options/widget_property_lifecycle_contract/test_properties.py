"""Complete original image/event comparisons, including deliberate image aliases."""
from pathlib import Path
import ctypes as C,hashlib,importlib.util,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('property_oracle',HERE/'original.py');o=importlib.util.module_from_spec(spec);spec.loader.exec_module(o)
class Mutation(C.Structure):_fields_=[('event',C.c_uint32),('address',C.c_uint32),('bytes',C.c_uint32),('value',C.c_uint64)]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def build():
 host=HERE/'host';host.mkdir(exist_ok=True);cc=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(cc.parent)+os.pathsep+env.get('PATH','')
 command=[str(cc),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-static','-shared',str(HERE/'bridge.cpp'),str(BASE/'widget_property_lifecycle_native/properties.cpp'),'-o',str(host/'properties.dll')]
 r=subprocess.run(command,env=env,capture_output=True,text=True);(host/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode();d=C.CDLL(str(host/'properties.dll'));U=C.c_uint32;P=C.c_void_p
 d.execute.argtypes=[U,P,C.c_size_t,U,U,U,P,P,U,U,U];d.execute.restype=U;d.result_value.restype=C.c_uint64;d.event_data.argtypes=[P,U];d.event_data.restype=U;d.is_busy.restype=U;return d
def main():
 d=build();rng=random.Random(0x15662c);cases=steps=bytes_compared=0;records=[]
 def case(entry,changes=(),offsets=(0,0x1000,0x2000),mutations=(),fail=0,reenter=0,optional=True):
  nonlocal cases,steps,bytes_compared
  data=bytearray(rng.getrandbits(8)for _ in range(0x4000));live,new,old=offsets
  seed=bytes(rng.getrandbits(8)for _ in range(2320));data[live:live+2320]=seed;data[new:new+2320]=seed;data[old:old+2320]=seed
  for at,n,value in changes:data[new+at:new+at+n]=value.to_bytes(n,'little')
  struct.pack_into('<I',data,live+0x4c,o.CLASS)
  m=o.Machine();m.write(o.ARENA,data);m.mutations=list(mutations);m.fail_at=fail or reenter
  if not optional:m.store(o.CLASS+0xdc,4,0)
  table=bytearray(m.bytes(o.CLASS,0x140));failed=False
  try:value,instructions=m.invoke(entry,*(o.ARENA+v for v in offsets))
  except o.Stop:failed=True;value=0x89abcdef01234567;instructions=m.steps
  actual=C.create_string_buffer(bytes(data),len(data));ctable=C.create_string_buffer(bytes(table),len(table));cs=(Mutation*len(mutations))(*(Mutation(*r)for r in mutations))
  status=d.execute(entry,actual,len(data),*offsets,ctable,cs,len(cs),fail,reenter);expected_status=6 if reenter else 5 if fail else 0
  assert status==expected_status,(cases,status,expected_status)
  assert d.result_value()==value,(cases,hex(d.result_value()),hex(value));assert bool(failed)==bool(fail or reenter)
  expected=m.bytes(o.ARENA,len(data));assert actual.raw==expected,(cases,entry,next((i,a,b)for i,(a,b)in enumerate(zip(actual.raw,expected))if a!=b))
  assert ctable.raw==m.bytes(o.CLASS,0x140)
  events=(C.c_uint64*(32*8))();n=d.event_data(events,len(events));decoded=[]
  for i in range(n):row=list(events[i*8:i*8+8]);decoded.append(row[:4+row[3]])
  assert decoded==m.events,(cases,decoded,m.events);assert not d.is_busy()
  cases+=1;steps+=instructions;bytes_compared+=len(data)+len(table);records.append(dict(entry=entry,offsets=offsets,changes=list(changes),mutations=list(mutations),fail=fail,reenter=reenter,optional=optional,events=decoded,result=value,instructions=instructions,output_sha256=hashlib.sha256(actual.raw+ctable.raw).hexdigest()))
  return decoded
 fields=[(0x5a0,4),(0x5a4,4),(0x5ac,4),(0x5b0,4),(0x5d4,4),(0x5d0,4),(0x5c0,8),(0x5c8,8),(0x5d8,4),(0x5dc,4),(0x5f8,4),(0x8d0,4),(0x8d4,4)]
 for entry in(0x14e7f8,0x15662c):
  case(entry)
  for at,n in fields:
   for value in(0,1,(1<<(n*8))-1,1<<(n*8-1)):case(entry,[(at,n,value)])
  for mask in range(64):case(entry,[(at,n,rng.getrandbits(n*8))for i,(at,n)in enumerate(fields)if mask>>(i%6)&1],optional=bool(mask%2))
  for shift in(0,8,16,32,128,1024):
   for offsets in((0,shift,0x2000),(0x1000,0,shift),(shift,0,0x2000),(0,0,0)):
    case(entry,[(at,n,rng.getrandbits(n*8))for at,n in fields],offsets=offsets)
 all_changes=[(at,n,0)for at,n in fields]
 events=case(0x15662c,all_changes)
 for i in range(1,len(events)+1):
  case(0x15662c,all_changes,fail=i);case(0x15662c,all_changes,reenter=i)
  for target in(0,0x1000,0x2000):
   for field in(0x5ac,0x5d4,0x5c8,0x5dc,0x8d0,0x8d4):case(0x15662c,all_changes,mutations=[(i,o.ARENA+target+field,4,0xdeadbeef)])
 case(0x15662c,all_changes,mutations=[(1,o.CLASS+0xdc,4,0)])
 # The integer executor is not a full CPU. Enforce the source memory alignment
 # domain here so a synthetic misaligned LD is not counted as PS2 behavior.
 alignment_rejections=0
 for shift in(1,4):
  m=o.Machine();m.zero(o.ARENA,0x4000)
  try:m.invoke(0x14e7f8,o.ARENA,o.ARENA+0x1000+shift,o.ARENA+0x2000)
  except AssertionError as error:
   assert error.args[0][0]=='Original load alignment';alignment_rejections+=1
  else:raise AssertionError('Misaligned source image was executed')
 pins={str(p):sha(p)for p in(Path(__file__),HERE/'bridge.cpp',HERE/'original.py',HERE/'source.py',BASE/'widget_property_lifecycle_native/properties.hpp',BASE/'widget_property_lifecycle_native/properties.cpp',BASE/'initial_input_contract/original_integer.py')}
 _,_,source_pins,_=o.source.listing();pins.update(source_pins)
 report=dict(status='passed',cases=cases,original_instructions=steps,compared_bytes=bytes_compared,alignment_rejections=alignment_rejections,source_pins=pins,scope=__doc__+' Source load/store alignment is enforced. Virtual method resolution/calls are explicit observable services; no invented geometry propagation.')
 (HERE/'cases.json').write_text(json.dumps(records,indent=2)+'\n');(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'},indent=2))
if __name__=='__main__':main()
