"""Compare complete object and shared descriptor bytes against original words."""
from pathlib import Path
import ctypes as C,hashlib,importlib.util,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('extended_packet_original',BASE/'extended_widget_packets_contract/original.py');original=importlib.util.module_from_spec(spec);spec.loader.exec_module(original)
def main():
 out=HERE/'host';out.mkdir(exist_ok=True);env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
 cmd=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-shared','-static-libgcc','-static-libstdc++',str(HERE/'bridge.cpp'),str(HERE/'packets.cpp'),str(BASE/'widget_packets_native/packets.cpp'),'-o',str(out/'packets.dll')]
 p=subprocess.run(cmd,env=env,text=True,capture_output=True,timeout=60);(out/'compile.log').write_text(p.stdout+p.stderr);p.check_returncode();dll_path=os.add_dll_directory('C:/msys64/mingw64/bin');lib=C.CDLL(str(out/'packets.dll'));lib.reset_packet.argtypes=[C.c_uint32]*3;lib.packet_context.argtypes=[C.c_uint32];lib.native_packet.argtypes=[C.c_uint32,C.c_void_p,C.c_void_p,C.c_uint32,C.c_uint32]
 rng=random.Random(0x166e78);cases=steps=values=0;material_mutation=False;display_mutation=False
 def compare(m,entry,raw,width,height,failed=False):
  nonlocal cases,steps,values
  m.store(original.WIDTH,4,width);m.store(original.HEIGHT,4,height)
  r=m.run_init(entry,raw);b=C.create_string_buffer(original.SIZE+220)
  status=lib.native_packet(entry,C.create_string_buffer(bytes(raw)),b,width,height)
  expected=r['object']+r['index']+struct.pack('<3I',7 if failed else 0,r['table_id'],1)
  if b.raw!=expected:raise AssertionError((cases,hex(entry),status,next((i,x,y)for i,(x,y)in enumerate(zip(b.raw,expected))if x!=y)))
  assert r['boundary']==failed and status==(7 if failed else 0)
  cases+=1;steps+=r['instructions'];values+=len(expected)
  return r
 dims=[0,1,2,3,447,448,479,480,639,640,641,2047,2048,4095,65535,0x7fffffff,0x80000000,0xfffffffd,0xffffffff]
 # Each shared owner traverses basic and extended initialization in both
 # orders. Initial bytes vary independently; no expected target templates.
 for context in (0,1):
  for run in range(36):
   m=original.Oracle(context,run*7&255);lib.reset_packet(context,run*7&255,0)
   seq=(0x14d998,0x150200,0x156478,0x166e78,0x1669b0,0x150200) if run%2 else (0x166e78,0x150200,0x14d998,0x1566dc,0x1669b0,0x150200)
   for i,entry in enumerate(seq):
    raw=bytearray(rng.randbytes(original.SIZE));struct.pack_into('<I',raw,0x4ec,(run+i)%2)
    for at in(0x5dc,0x5ee4):struct.pack_into('<I',raw,at,rng.choice((0,1,2,0xffffffff,rng.getrandbits(32))))
    compare(m,entry,raw,dims[(run+i)%len(dims)],dims[(run*3+i)%len(dims)])
 # Same allocation survives real idle context transitions for each entry.
 for entry in original.ENTRIES:
  for bank in(0,1):
   m=original.Oracle(0,0xce);lib.reset_packet(0,0xce,0)
   for context in(0,1,0):
    m.store(original.CONTEXT,4,context);lib.packet_context(context)
    raw=bytearray(rng.randbytes(original.SIZE));struct.pack_into('<I',raw,0x4ec,bank)
    compare(m,entry,raw,640,448)
 # Original assertion prefix: wrapper's+4d0 and each first GIF tag survive.
 for context in(0,1):
  for entry in original.ENTRIES:
   raw=bytearray(rng.randbytes(original.SIZE));struct.pack_into('<I',raw,0x4ec,1)
   m=original.Oracle(context,0xa5,True);lib.reset_packet(context,0xa5,1);compare(m,entry,raw,640,448,True)
 # Original-word mutation sensitivity proves that the compared banks include
 # the independent+5ee4 material and both display words.
 for entry,field,offset in((0x166e78,0x5ee4,0x1ab0),(0x166e78,0x5dc,0x970),(0x150200,None,0x790)):
  results=[]
  for value in(0,1):
   raw=bytearray(original.SIZE)
   if field is not None:struct.pack_into('<I',raw,field,value)
   m=original.Oracle();lib.reset_packet(0,0x5a,0);results.append(compare(m,entry,raw,640+value if field is None else 640,448+value if field is None else 448)['object'])
  assert results[0][offset:offset+32]!=results[1][offset:offset+32]
 paths=[Path(__file__),HERE/'bridge.cpp',HERE/'packets.cpp',HERE/'packets.hpp',HERE/'shared_helpers.inc',BASE/'extended_widget_packets_contract/original.py',BASE/'widget_packets_native/packets.cpp',BASE/'widget_packets_native/metadata.hpp']
 report=dict(status='passed',cases=cases,compared_bytes=values,original_instructions=steps,allocation_assertion_cases=6,mutation_cases=6,shared_owner='Cold from both components; basic and extended calls reuse one descriptor allocation, including idle0/1/0 context changes',inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in paths},scope='Complete original object/index bytes and allocation/assertion prefixes. No GPU submission or rendering equivalence.')
 (HERE/'host_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='inputs'}))
if __name__=='__main__':main()
