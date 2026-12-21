"""Full object/index comparison with actual Core/Primitive original words."""
from pathlib import Path
import ctypes as C,hashlib,importlib.util,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('packet_original',BASE/'widget_packets_contract/original.py');original=importlib.util.module_from_spec(spec);spec.loader.exec_module(original)
def main():
 out=HERE/'host';out.mkdir(exist_ok=True);env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
 cmd=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-shared','-static-libgcc','-static-libstdc++',str(HERE/'bridge.cpp'),str(HERE/'packets.cpp'),'-o',str(out/'packets.dll')]
 p=subprocess.run(cmd,env=env,text=True,capture_output=True,timeout=60);(out/'compile.log').write_text(p.stdout+p.stderr);p.check_returncode();dll_path=os.add_dll_directory('C:/msys64/mingw64/bin');lib=C.CDLL(str(out/'packets.dll'));lib.reset_packet.argtypes=[C.c_uint32]*3;lib.packet_context.argtypes=[C.c_uint32];lib.native_packet.argtypes=[C.c_uint32,C.c_void_p,C.c_void_p]
 rng=random.Random(0x14d998);cases=steps=values=0
 for context in(0,1):
  for run in range(72):
   poison=rng.randrange(256);m=original.Oracle(context,poison);lib.reset_packet(context,poison,0)
   for entry in(0x14d998,0x1566dc,0x156478,0x1566dc):
    raw=bytearray(rng.randbytes(original.SIZE));struct.pack_into('<I',raw,0x4ec,rng.getrandbits(32)if entry==0x14d998 else run%2);struct.pack_into('<I',raw,0x904,rng.choice((0,1,0x7fffffff,0x80000000,0xffffffff)));struct.pack_into('<I',raw,0x5dc,rng.choice((0,1,2,0xffffffff,rng.getrandbits(32))))
    r=m.run_init(entry,raw);a=C.create_string_buffer(bytes(raw));b=C.create_string_buffer(original.SIZE+220);status=lib.native_packet(entry,a,b)
    expected=r['object']+r['index']+struct.pack('<3I',0,r['table_id'],1)
    if b.raw!=expected:raise AssertionError((context,run,hex(entry),status,next((i,x,y)for i,(x,y)in enumerate(zip(b.raw,expected))if x!=y)))
    assert not r['boundary'] and len(r['events'])==1
    cases+=1;steps+=r['instructions'];values+=len(expected)
 #Each entry cold-starts independently, then context changes through the
 #owner's idle boundary while the same original lookup allocation survives.
 for first in(0x14d998,0x1566dc,0x156478):
  for bank in(0,1):
   m=original.Oracle(0,0xce);lib.reset_packet(0,0xce,0)
   for context,entry in((0,first),(1,first),(0,first)):
    m.store(original.CONTEXT,4,context);lib.packet_context(context)
    raw=bytearray(rng.randbytes(original.SIZE));struct.pack_into('<I',raw,0x4ec,bank);struct.pack_into('<I',raw,0x5dc,0);struct.pack_into('<I',raw,0x904,0x80000000)
    r=m.run_init(entry,raw);b=C.create_string_buffer(original.SIZE+220);status=lib.native_packet(entry,C.create_string_buffer(bytes(raw)),b)
    assert status==0 and b.raw==r['object']+r['index']+struct.pack('<3I',0,r['table_id'],1),(first,bank,context)
    cases+=1;steps+=r['instructions'];values+=len(b.raw)
 #Original assertion is a stopping resource boundary, never a returned success.
 for entry in(0x14d998,0x1566dc,0x156478):
  raw=bytearray(rng.randbytes(original.SIZE));struct.pack_into('<I',raw,0x4ec,0);m=original.Oracle(0,0xa5,True);r=m.run_init(entry,raw);lib.reset_packet(0,0xa5,1);b=C.create_string_buffer(original.SIZE+220);status=lib.native_packet(entry,C.create_string_buffer(bytes(raw)),b)
  assert r['boundary']and status==7 and b.raw==r['object']+r['index']+struct.pack('<3I',7,0,1)
  cases+=1;steps+=r['instructions'];values+=len(b.raw)
 paths=[Path(__file__),HERE/'bridge.cpp',HERE/'packets.cpp',HERE/'packets.hpp',HERE/'metadata.hpp',BASE/'widget_packets_contract/original.py']
 report=dict(status='passed',cases=cases,compared_bytes=values,original_instructions=steps,index_allocations='one per cold owner, reused across four entries',allocation_assertion_cases=3,inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in paths},scope='Complete original object and shared index bytes; real original GIF/A+D helpers execute. Resource allocator is explicit. No GPU submission or PS2 rendering equivalence.')
 (HERE/'host_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='inputs'}))
if __name__=='__main__':main()
