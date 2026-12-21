"""Original15e030/15e110/705dc header construction vs full native object bytes.
Logical REF addresses/counts are compared; no DMA/GPU/resource ownership success
is implied by producing these packet words.
"""
from pathlib import Path
import ctypes,hashlib,importlib.util,itertools,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host';HOST.mkdir(exist_ok=True);sys.path.insert(0,str(BASE/'initial_composition_contract'))
def load(n,p):s=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
base=load('bitmap_upload_machine',BASE/'initial_composition_contract/original_runner.py');source=load('bitmap_upload_words',BASE/'background_widget_contract/source_tools.py');words,assembly,refs,_=source.listing()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
pins={str(p):sha(p)for p in(Path(__file__),HERE/'upload.cpp',HERE/'upload.hpp',HERE/'bridge.cpp',BASE/'background_widget_contract/source_tools.py',BASE/'initial_composition_contract/original_runner.py',BASE/'initial_composition_contract/source_tools.py',BASE/'focus_navigation_contract/original.py',BASE/'focus_navigation_contract/navigation_model.py',BASE/'focus_navigation_contract/source_pin.py',BASE/'initial_input_contract/original_integer.py',source.ELF)}
for relative,h in refs.items():p=BASE/'background_widget_contract'/relative;assert sha(p)==h;pins[str(p)]=h
def short(p):
 buf=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),buf,len(buf));assert 0<n<len(buf);return buf.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
c=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',short(HERE/'upload.cpp'),short(HERE/'bridge.cpp'),'-o',str(HOST/'upload.dll')],env=env,capture_output=True,text=True);(HOST/'compile.log').write_text(c.stdout+c.stderr,encoding='utf-8',newline='\n')
if c.returncode:print(c.stdout+c.stderr)
c.check_returncode();dllpath=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HOST/'upload.dll'));lib.bitmap_upload_run.argtypes=[ctypes.POINTER(ctypes.c_uint8)]*2;lib.bitmap_upload_run.restype=ctypes.c_uint
OBJ=0x2100000;SIZE=0xec0;OUT=16+SIZE;rng=random.Random(0x15e030);cases=[]
for entry,bank,extent,depth in itertools.product((0x15e030,0x15e110),(0,1),(0,1,15,16,20,255,65535,0x7fffffff,0x80000000,0xffffffff),(0,1,2,3,4,0x80000000,0xffffffff)):
 image=bytearray(rng.randbytes(SIZE))
 for at,v in((0x4ec,bank),(0xe78,extent),(0xe7c,extent^0x55aa),(0xe74,depth),(0xe90,rng.choice((0,0x1b8e10,0x8abcdef0,0xffffffff))),(0xe94,rng.getrandbits(32))):struct.pack_into('<I',image,at,v)
 cases.append(struct.pack('<I',entry)+image)
instructions=total=0;digest=hashlib.sha256();inputs=hashlib.sha256()
for index,payload in enumerate(cases):
 entry=struct.unpack_from('<I',payload)[0];m=base.Machine();m.words=words;m.write(OBJ,payload[4:]);_,steps=m.invoke(entry,OBJ);instructions+=steps
 want=struct.pack('<4I',0,0,4,0)+m.bytes(OBJ,SIZE);out=(ctypes.c_uint8*OUT)();lib.bitmap_upload_run((ctypes.c_uint8*len(payload)).from_buffer_copy(payload),out);got=bytes(out)
 if got!=want:
  for name,data in(('actual',got),('expected',want),('input',payload)):(HOST/f'failure.{name}.bin').write_bytes(data)
  raise AssertionError(dict(case=index,entry=hex(entry),byte=next(i for i,(a,b)in enumerate(zip(got,want))if a!=b)))
 total+=len(got);digest.update(got);inputs.update(payload)
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',cases=len(cases),original_instructions=instructions,compared_bytes=total,compared_sha256=digest.hexdigest(),inputs_sha256=inputs.hexdigest(),source_pins=pins,scope=__doc__+' Both banks, wrapped32-bit byte-count products, unsigned shift, full DMA count versus low16 VIF count, masked28-bit addresses and palette64-qword constant. No target/GPU/hardware/PS2 runtime claim.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
