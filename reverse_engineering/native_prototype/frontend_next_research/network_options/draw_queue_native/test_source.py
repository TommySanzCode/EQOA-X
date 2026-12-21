"""Original command-queue append semantics; no renderer or successful GPU service."""
from pathlib import Path
import csv,ctypes,hashlib,importlib.util,json,os,random,struct,subprocess
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def load(n,p):s=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
elf=load('queue_elf',BASE/'initial_input_contract/source_pin.py');integer=load('queue_integer',BASE/'initial_input_contract/original_integer.py');raw=elf.original()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
pins={str(p):sha(p)for p in(Path(__file__),HERE/'queue.cpp',HERE/'queue.hpp',HERE/'bridge.cpp',BASE/'live_geometry_native/geometry.hpp',elf.ELF,BASE/'initial_input_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py')};words={}
for address,size,listing in((0x171828,20,BASE/'inherited_context_contract/export_04/instructions.tsv'),(0x178a68,28,BASE/'background_widget_contract/export_06/instructions.tsv'),(0x178ac0,196,BASE/'background_widget_contract/export_06/instructions.tsv')):
 pins[str(listing)]=sha(listing);rows={int(r['address'],16):r for r in csv.DictReader(listing.read_text().splitlines(),delimiter='\t')}
 for at in range(address,address+size,4):
  b=bytes.fromhex(rows[at]['bytes']);assert b==elf.raw(raw,at,4);words[at]=int.from_bytes(b,'little')
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',short(HERE/'queue.cpp'),short(HERE/'bridge.cpp'),'-o',str(HERE/'host.dll')],env=env,capture_output=True,text=True);(HERE/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n');r.check_returncode()
dll_directory=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HERE/'host.dll'));lib.queue_run.argtypes=[ctypes.POINTER(ctypes.c_uint32)]*2;lib.queue_run.restype=ctypes.c_uint
rng=random.Random(0x51475531);cases=[]
for entry in(0x171828,0x178ac0,0x178a68):
 for count in(0,1,2,8,0x7ffffff,0x8000000,0x8000001,0xfffffff,0xffffffff):
  for used in(0,16,32,48):
   for packet in(0,0x40000d0,0xf40000d0,0xffffffff):
    image=[rng.getrandbits(32)for _ in range(1024)];image[:3]=[0x60100,0x60100+used,count]
    cases.append([entry,0x60000 if entry==0x178a68 else packet,0x60000,*image])
instructions=0;all_inputs=bytearray();all_expected=bytearray();all_actual=bytearray()
for index,row in enumerate(cases):
 m=integer.Machine(words);m.store(0x10e4778,4,row[2])
 for i,v in enumerate(row[3:]):m.store(0x60000+i*4,4,v)
 # Independent original helper execution supplies only an observation for the
 # void append functions; it does not supply game behavior or bypass a call.
 remaining,_=m.invoke(0x178a68,row[2]);remaining&=0xffffffff
 m.invoke(row[0],row[1]);instructions+=m.steps
 appended=int(row[0]!=0x178a68 and bool(row[1])and 0<integer.signed(remaining,32))
 want=[0,0,remaining,appended,m.load(0x10e4778,4)]+[m.load(0x60000+i*4,4)for i in range(1024)]
 expected=struct.pack('<1029I',*want);out=(ctypes.c_uint32*1029)();lib.queue_run((ctypes.c_uint32*1027)(*row),out);actual=bytes(out)
 assert actual==expected,dict(case=index,entry=hex(row[0]),word=next((i for i in range(1029)if actual[i*4:i*4+4]!=expected[i*4:i*4+4]),None))
 all_inputs+=struct.pack('<1027I',*row);all_expected+=expected;all_actual+=actual
for name,b in(('inputs',all_inputs),('expected',all_expected),('actual',all_actual)):(HERE/f'{name}.bin').write_bytes(b)
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',cases=len(cases),original_instructions=instructions,compared_bytes=len(all_actual),source_pins=pins,input_sha256=sha(HERE/'inputs.bin'),integrated=False,actual_emulator_executed=False,scope=__doc__+' Complete mapped images, zero/full/wrapped capacity and28-bit references. Queuing is not rendering.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
