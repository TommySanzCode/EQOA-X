"""Complete original Core transition and arithmetic execution over bounded images."""
from pathlib import Path
import csv,ctypes,hashlib,importlib.util,itertools,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
sys.path.insert(0,str(BASE/'button_visual_contract'))
def load(name,path):s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
original=load('core_transition_original',BASE/'button_visual_contract/original.py');elf=load('core_transition_elf',BASE/'initial_input_contract/source_pin.py');raw=elf.original()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
pins={};extra={};folder=BASE/'initial_input_contract/export_04';entries={int(r['address'],16)for r in csv.DictReader((folder/'functions.tsv').read_text().splitlines(),delimiter='\t')};active=False
for r in csv.DictReader((folder/'instructions.tsv').read_text().splitlines(),delimiter='\t'):
 pc=int(r['address'],16)
 if pc in entries:active=pc in(0x14d89c,0x14d900,0x14d930,0x14d95c)
 if active:b=bytes.fromhex(r['bytes']);assert len(b)==4 and b==elf.raw(raw,pc,4);extra[pc]=int.from_bytes(b,'little')
for p in[Path(__file__),HERE/'transition.cpp',HERE/'transition.hpp',HERE/'bridge.cpp',elf.ELF,BASE/'button_visual_contract/original.py',BASE/'button_visual_contract/source.py',BASE/'initial_composition_contract/original_runner.py',BASE/'focus_navigation_contract/original.py',BASE/'initial_input_contract/original_integer.py',*[folder/n for n in('instructions.tsv','functions.tsv','decompiled.c')],BASE/'button_visual_contract/source_evidence.json']:pins[str(p)]=sha(p)
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',short(HERE/'transition.cpp'),short(HERE/'bridge.cpp'),'-o',str(HERE/'host.dll')],env=env,capture_output=True,text=True);(HERE/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8');r.check_returncode()
dll_directory=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HERE/'host.dll'));lib.core_transition.argtypes=[ctypes.c_uint32,ctypes.POINTER(ctypes.c_ubyte),ctypes.POINTER(ctypes.c_ubyte)];lib.core_transition.restype=ctypes.c_uint
m=original.Machine();m.words.update(extra);rng=random.Random(0x14d89c);cases=[]
def image(entry,current,goal,divisor,fraction,enabled=1):
 b=bytearray(rng.randbytes(0x620));opacity=entry==0x14d89c;flag,descriptor=(0x504,0x518)if opacity else(0x53c,0x540);struct.pack_into('<I',b,flag,enabled);struct.pack_into('<4Q',b,descriptor,*[v&((1<<64)-1)for v in(current,goal,divisor,fraction)]);return b
for entry,goal,divisor,fraction in itertools.product((0x14d89c,0x14d95c),(1,2,7,1000,1000000),(1,2,8,1024),(0,1,32768,65536)):
 for current in(0,goal//2,goal-1,goal):cases.append((entry,image(entry,current,goal,divisor,fraction,rng.choice((1,7,0xffffffff)))))
# Equal endpoint paths preserve unused fields, including full64 fractions.
for entry,current,divisor,fraction in itertools.product((0x14d89c,0x14d95c),(0,-1,-(1<<63),(1<<63)-1),(0,-1),(0xffffffffffffffff,0x8000000000000000,0x123456789abcdef0)):
 cases.append((entry,image(entry,current,current,divisor,fraction)))
for entry in(0x14d89c,0x14d95c,0x14d900,0x14d930):
 for _ in range(24):cases.append((entry,image(entry,rng.getrandbits(64),rng.getrandbits(64),rng.getrandbits(64),rng.getrandbits(64),0)))
inputs=bytearray();expected=bytearray();actual=bytearray();instructions=0
def compare(entry,b):
 global instructions
 m.memory={};m.r=[0]*32;m.steps=0;m.hi=m.lo=0;m.f=[0]*32;m.write(original.OBJ,b);m.api=lambda pc:(_ for _ in()).throw(AssertionError(('Unknown original Core dependency',hex(pc))))
 _,n=m.invoke(entry,original.OBJ);want=bytes(4)+m.bytes(original.OBJ,0x620);out=(ctypes.c_ubyte*0x624)();lib.core_transition(entry,(ctypes.c_ubyte*0x620).from_buffer_copy(b),out);got=bytes(out)
 if got!=want:
  (HERE/'first_failure.actual.bin').write_bytes(got);(HERE/'first_failure.expected.bin').write_bytes(want);raise AssertionError(dict(entry=hex(entry),offset=next(i for i,(a,b)in enumerate(zip(got,want))if a!=b)))
 inputs.extend(struct.pack('<I',entry)+b);expected.extend(want);actual.extend(got);instructions+=n;return bytearray(got[4:])
for entry,b in cases:compare(entry,b)
for entry in(0x14d89c,0x14d95c):
 b=image(entry,0,1000,8,0);steps=[]
 for i in range(45):b=compare(entry,b);steps.append(struct.unpack_from('<I',b,0x504 if entry==0x14d89c else 0x53c)[0])
 assert steps[40]==1 and steps[41]==0 and steps[42]==0
for name,b in(('inputs',inputs),('expected',expected),('actual',actual)):(HERE/f'{name}.bin').write_bytes(b)
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',cases=len(cases)+90,original_instructions=instructions,compared_bytes=len(actual),source_pins=pins,fixture_sha256=sha(HERE/'inputs.bin'),scope=__doc__+' Software multiply/divide instructions execute; no clock or assumed frame cadence. Not integrated into the frozen scene owner.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
