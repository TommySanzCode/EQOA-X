"""Complete canonical Pane packet images versus actual color/geometry instructions.

Quarter-wave input is the already recovered full original initializer resource.
Original finite FPU interpretation and native integer binary32 rounding are
separate implementations. This is not PS2 execution or a pixel comparison.
"""
from pathlib import Path
import ctypes,hashlib,importlib.util,json,os,random,re,struct,subprocess,sys
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;REF=BASE/'rounded_pointer_contract';sys.dont_write_bytecode=True;sys.path.insert(0,str(REF))
spec=importlib.util.spec_from_file_location('pane_mesh_original',REF/'original_runner.py');original=importlib.util.module_from_spec(spec);spec.loader.exec_module(original)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
pins={str(p):sha(p)for p in(Path(__file__),HERE/'mesh.cpp',HERE/'mesh.hpp',HERE/'bridge.cpp',BASE/'core_resources_native/resources.cpp',BASE/'core_resources_native/resources.hpp',BASE/'core_resources_native/original_table.inc',REF/'original_runner.py',REF/'source_tools.py',REF/'source_words.json',REF/'references/FPU.cpp',BASE/'pane_geometry_contract/original_runner.py',BASE/'initial_composition_contract/original_runner.py',BASE/'focus_navigation_contract/original.py',BASE/'initial_input_contract/original_integer.py')}
pins[str(HERE/'sample_math.hpp')]=sha(HERE/'sample_math.hpp')
for n in('pane_geometry_contract','initial_composition_contract'):
 p=BASE/n/'source_words.json';pins[str(p)]=sha(p)
for folder in(*REF.glob('export_*'),BASE/'pane_geometry_contract/export_01'):
 if folder.is_dir():
  for n in('functions.tsv','instructions.tsv','decompiled.c'):p=folder/n;pins[str(p)]=sha(p)
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-shared',short(HERE/'mesh.cpp'),short(HERE/'bridge.cpp'),short(BASE/'core_resources_native/resources.cpp'),'-o',str(HERE/'host.dll')],env=env,capture_output=True,text=True)
(HERE/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();dll_directory=os.add_dll_directory('C:/msys64/mingw64/bin');lib=ctypes.CDLL(str(HERE/'host.dll'));lib.pane_mesh_run.argtypes=[ctypes.POINTER(ctypes.c_uint8)]*2;lib.pane_mesh_run.restype=ctypes.c_uint
m=original.Machine();raw=m.data;p=BASE.parents[2]/'extracted/NTGUI2.ELF';assert p.read_bytes()==raw;pins[str(p)]=sha(p)
table=[int(v,16)for v in re.findall(r'0x([0-9a-fA-F]{8})', (BASE/'core_resources_native/original_table.inc').read_text())];assert len(table)==16385
for i,v in enumerate(table):m.store(0x10cd6d0+i*4,4,v)
SIZE=0x5f00;OBJ=0x2100000;OUT=SIZE+8;rng=random.Random(0x167e6c);entries=(0x167e6c,0x167ecc,0x169d18,0x16831c,0x1692e0,0x169950,0x169988,0x16a868,0x16b420,0x16c904);cases=[]
for entry in entries:
 for bank in(0,1):
  for variant in range(16):
   b=bytearray(rng.randbytes(SIZE));w,h=((0,0),(1,1),(32,32),(511,513),(5120,448),(5632,640),(32767,32767),(4096,2048))[variant%8]
   fields={0x4ec:bank,0x5ac:w,0x5b0:h,0x5ed0:(0,1,352,-352,32767,-32767,3,-3)[variant%8],0x618:(0,1,128,255,0x7fffffff,0x80000000,0xffffffff,254)[variant%8],0x5e90:0,0x5a0:(variant*13-65535)&0xffffffff,0x5a4:(65535-variant*97)&0xffffffff,0x5d4:(0,1,0x80000000,0xffffffff)[variant%4],0x4dc:(0x6c00,0,0xffffffff,0x87654321)[variant%4],0x4e0:(0x7200,0,0xffffffff,0x76543210)[variant%4]}
   for i in range(4):
    fields[0x5eb0+i*4]=0 if variant<2 else(128 if variant<8 else rng.randrange(32768))
    fields[0x5ec0+i*4]=(variant+i)%4 if entry in(0x167e6c,0x169d18)else(variant+i)%2
    fields[0x5ed4+i*4]=(0,1,0xffffffff,0x80000000)[(variant+i)%4]
   for off,v in fields.items():struct.pack_into('<I',b,off,v&0xffffffff)
   cases.append(struct.pack('<I',entry)+b)
# Independent randomized dimensions/asymmetric borders expose reductions and
# byte-preserving copies; whole canonical images include untouched bank/Q/Z data.
for i in range(80):
 entry=entries[i%len(entries)];b=bytearray(rng.randbytes(SIZE));fields={0x4ec:i%2,0x5ac:rng.randrange(32768),0x5b0:rng.randrange(32768),0x5ed0:rng.randrange(-32767,32768),0x618:rng.getrandbits(32),0x5e90:0}
 for n in range(4):fields[0x5eb0+n*4]=rng.randrange(32768);fields[0x5ec0+n*4]=rng.randrange(4 if entry in(0x167e6c,0x169d18)else 2);fields[0x5ed4+n*4]=rng.choice((0,1,0xffffffff))
 for off,v in fields.items():struct.pack_into('<I',b,off,v&0xffffffff)
 cases.append(struct.pack('<I',entry)+b)
instructions=compared=0;ih=hashlib.sha256();ah=hashlib.sha256();stats={hex(e):dict(cases=0,instructions=0)for e in entries}
for index,payload in enumerate(cases):
 entry,=struct.unpack_from('<I',payload);image=payload[4:];m.write(OBJ,image);_,steps=m.invoke(entry,OBJ);instructions+=steps
 want=struct.pack('<2I',0,0)+m.bytes(OBJ,SIZE);out=(ctypes.c_uint8*OUT)();lib.pane_mesh_run((ctypes.c_uint8*len(payload)).from_buffer_copy(payload),out);got=bytes(out)
 if got!=want:
  for n,b in(('actual',got),('expected',want),('input',payload)):(HERE/f'first_failure.{n}.bin').write_bytes(b)
  offset=next(i for i,(a,b)in enumerate(zip(got,want))if a!=b);raise AssertionError(dict(case=index,entry=hex(entry),byte=offset,object_offset=hex(offset-8),actual=got[offset:offset+16].hex(),expected=want[offset:offset+16].hex()))
 ih.update(payload);ah.update(got);compared+=len(got);stats[hex(entry)]['cases']+=1;stats[hex(entry)]['instructions']+=steps
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',cases=len(cases),original_instructions=instructions,compared_bytes=compared,entries=stats,source_pins=pins,input_sha256=ih.hexdigest(),actual_sha256=ah.hexdigest(),scope=__doc__+' Full0x5f00 image, both banks, four color shapes, geometry shapes0/1, signed styles/opacity wrapping, asymmetric reduction and full copied Q/Z/tag words. Mode1 and geometry shapes2/3 remain explicit gaps. No aggregate raw conversion images retained.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps({k:v for k,v in report.items()if k not in('source_pins','entries')}))
