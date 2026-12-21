"""Compare actual bitmap construction/packet bytes and shared index ownership."""
from pathlib import Path
import ctypes as C,hashlib,importlib.util,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('bitmap_packet_oracle',HERE/'original.py');original=importlib.util.module_from_spec(spec);spec.loader.exec_module(original)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
paths=[Path(__file__),HERE/'packets.cpp',HERE/'packets.hpp',HERE/'bridge.cpp',HERE/'original.py',BASE/'widget_packets_contract/original.py',BASE/'widget_packets_native/metadata.hpp',BASE/'background_widget_contract/source_tools.py',BASE/'initial_composition_contract/original_runner.py',BASE/'focus_navigation_contract/original.py',BASE/'initial_input_contract/original_integer.py',original.bitmap.ELF]
pins={str(p):sha(p)for p in paths}
for p,h in original.exports.items():pins[str(BASE/'background_widget_contract'/p)]=h
def short(p):
 b=C.create_unicode_buffer(32768);n=C.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-static-libgcc','-static-libstdc++','-shared',short(HERE/'packets.cpp'),short(HERE/'bridge.cpp'),'-o',str(HERE/'host.dll')],env=env,capture_output=True,text=True);(HERE/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();dll_path=os.add_dll_directory('C:/msys64/mingw64/bin');lib=C.CDLL(str(HERE/'host.dll'));lib.reset_packet.argtypes=[C.c_uint32]*3;lib.packet_context.argtypes=[C.c_uint32];lib.native_packet.argtypes=[C.c_uint32,C.c_void_p,C.c_void_p]
rng=random.Random(0x15da64);m=original.Oracle();cases=steps=compared=0;actual=bytearray();expected=bytearray();inputs=bytearray();visited=set()
entries=(0x15da3c,0x15da64,0x15ec5c,0x15de6c,0x15e1bc,0x15e2cc,0x15e3ec,0x15e030,0x15e110)
def check(entry,raw,context,poison=0x5a,fail=False,reset=True):
 global cases,steps,compared
 if reset:m.reset(context,poison,fail);lib.reset_packet(context,poison,int(fail))
 else:m.store(original.CONTEXT,4,context);lib.packet_context(context)
 result=m.run_init(entry,raw);output=C.create_string_buffer(original.SIZE+220);status=lib.native_packet(entry,C.create_string_buffer(bytes(raw)),output)
 want=result['object']+result['index']+struct.pack('<3I',7 if fail else 0,result['table_id'],sum(e[0]==1 for e in result['events']));got=output.raw
 if got!=want:
  (HERE/'first_failure.actual.bin').write_bytes(got);(HERE/'first_failure.expected.bin').write_bytes(want);(HERE/'first_failure.input.bin').write_bytes(raw);detail=dict(case=cases,entry=hex(entry),context=context,offset=next(i for i,(a,b)in enumerate(zip(got,want))if a!=b),status=status,expected_status=7 if fail else 0)
  (HERE/'first_failure.json').write_text(json.dumps(detail,indent=2)+'\n',encoding='utf-8');raise AssertionError(detail)
 assert result['boundary']==fail and status==(7 if fail else 0);actual.extend(got);expected.extend(want);inputs.extend(struct.pack('<6I',entry,context,poison,int(fail),int(reset),original.SIZE)+raw);cases+=1;steps+=result['instructions'];compared+=len(want);visited.update(m.visited)
dimensions=[(20,20),(640,56),(640,64),(1,1),(0,0),(255,17),(1024,1024),(0xffffffff,16),(0x80000000,0xffffffff),(0x40000000,0x40000000)]
for context in(0,1):
 for run in range(20):
  for i,entry in enumerate(entries):
   raw=bytearray(rng.randbytes(original.SIZE));w,h=dimensions[(run+i)%len(dimensions)]
   for at,value in((0x4ec,(run+i)%2),(0xe78,w),(0xe7c,h),(0xe84,(0,1,2,0x13,0xffffffff)[run%5]),(0xe74,rng.getrandbits(32)),(0xe90,rng.getrandbits(32)),(0xe94,rng.getrandbits(32))):struct.pack_into('<I',raw,at,value)
   check(entry,raw,context,run*7&255,reset=i==0)
 # The original failure prefix includes middle-hook writes and first GIF tag.
 for entry in(0x15da64,0x15de6c,0x15e1bc,0x15e2cc,0x15e3ec):
  raw=bytearray(rng.randbytes(original.SIZE))
  for at,value in((0x4ec,0),(0xe78,20),(0xe7c,20),(0xe84,0),(0xe74,4)):struct.pack_into('<I',raw,at,value)
  check(entry,raw,context,0xa5,True)
assert all(sha(p)==h for p,h in pins.items());(HERE/'actual.bin').write_bytes(actual);(HERE/'expected.bin').write_bytes(expected);(HERE/'inputs.bin').write_bytes(inputs)
report=dict(status='passed',cases=cases,original_instructions=steps,compared_bytes=compared,allocation_assertion_cases=10,source_pins=pins,visited_words=len(visited),scope=__doc__+' All original helper instructions and bank copies execute. Allocation/assertion only are services; no GPU drawing, DMA, file IO, original hardware or PS2 runtime claim.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
