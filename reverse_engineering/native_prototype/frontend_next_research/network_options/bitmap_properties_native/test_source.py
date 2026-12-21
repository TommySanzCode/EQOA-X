"""Original SimpleBmp property/default dispatch against native object bytes."""
from pathlib import Path
import ctypes as C,hashlib,importlib.util,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def load(name,path):s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
original=load('bitmap_original_properties',BASE/'widget_factory_contract/original_properties.py');meta=json.loads((HERE/'metadata.json').read_text());klass=0x1c59f0;original.CLASSES[klass]=meta['class_metadata'];size=0xec0
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
paths=[Path(__file__),HERE/'properties.cpp',HERE/'properties.hpp',HERE/'metadata.inc',HERE/'metadata.json',HERE/'bridge.cpp',BASE/'widget_factory_contract/original_properties.py',BASE/'widget_factory_contract/source.py',BASE/'initial_composition_contract/original_runner.py',BASE/'focus_navigation_contract/original.py',BASE/'initial_input_contract/original_integer.py']
pins={str(p):sha(p)for p in paths};pins.update(meta['source_pins'])
def short(p):
 b=C.create_unicode_buffer(32768);n=C.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-static-libgcc','-static-libstdc++','-shared',short(HERE/'properties.cpp'),short(HERE/'bridge.cpp'),'-o',str(HERE/'host.dll')],capture_output=True,text=True,env=env);(HERE/'compile.log').write_text(r.stdout+r.stderr,encoding='utf-8');r.check_returncode()
lib=C.CDLL(str(HERE/'host.dll'));lib.native_defaults.argtypes=[C.c_void_p,C.c_size_t,C.c_uint32,C.c_uint32];lib.native_apply.argtypes=[C.c_void_p,C.c_size_t,C.c_uint32,C.c_void_p,C.c_size_t,C.c_uint32]
class Property(C.Structure):_fields_=[('key',C.c_uint32),('bits',C.c_uint64),('indirect',C.c_void_p),('indirect_bytes',C.c_size_t)]
m=original.Machine();cases=[];rng=random.Random(0x1c59f0)
for chain in(True,False):
 entries=[p for c in(m.chain(klass)if chain else[original.CLASSES[klass]])for p in c['properties']]
 cases.append(([],True,chain))
 for trial in range(40):
  values=[]
  for p in rng.sample(entries,min(24,len(entries))):
   value=bytes(rng.getrandbits(8)for _ in range(16))if p['setter']in(0x1525c0,0x1525d0)else(rng.getrandbits(32)<<32 if p['setter']==0x15260c else rng.getrandbits(64));values.append((p['key'],value))
  values +=[(0xaa,0xffffffff),(0xa8,0x87654321),(0xab,0x80000001),(0xa9,0x12345678),(0xffffffff,7),(0x80000000,8)]
  cases.append((values,bool(trial%2),chain))
 for p in original.CLASSES[klass]['properties']:
  for value in(0,0x100000000,0xffffffffffffffff):cases.append(([(p['key'],bytes(range(16))if p['setter']==0x1525d0 else value)],True,chain))
actual=bytearray();expected=bytearray();steps=0;records=[]
for index,(values,defaults,chain)in enumerate(cases):
 result=m.apply(klass,values,defaults,chain);assert not result['allocations'];wanted=bytes.fromhex(result['object_hex']);buf=C.create_string_buffer(bytes((i*29+0xa5)&255 for i in range(size)));requests=(Property*len(values))();owned=[]
 for i,(key,value)in enumerate(values):
  if isinstance(value,bytes):data=C.create_string_buffer(value);owned.append(data);requests[i]=Property(key,original.DATA+i*32,C.addressof(data),len(value))
  else:requests[i]=Property(key,value,None,0)
 if defaults:assert lib.native_defaults(buf,size,klass,int(chain))==0
 assert lib.native_apply(buf,size,klass,requests,len(values),int(chain))==0
 got=buf.raw[:size]
 if got!=wanted:
  (HERE/'first_failure.actual.bin').write_bytes(got);(HERE/'first_failure.expected.bin').write_bytes(wanted);raise AssertionError(dict(case=index,offset=next(i for i,(x,y)in enumerate(zip(got,wanted))if x!=y),defaults=defaults,chain=chain))
 assert buf.raw[size:]==b'\0';actual+=got;expected+=wanted;steps+=result['instructions'];records.append(dict(defaults=defaults,chain=chain,values=[dict(key=k,hex=v.hex())if isinstance(v,bytes)else dict(key=k,value=v)for k,v in values]))
assert all(sha(p)==h for p,h in pins.items());(HERE/'actual.bin').write_bytes(actual);(HERE/'expected.bin').write_bytes(expected);(HERE/'fixtures.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
report=dict(status='passed',cases=len(cases),original_instructions=steps,compared_bytes=len(actual),class_id=klass,source_pins=pins,scope=__doc__+' Original table sorting, all inherited/own setters and ordered duplicates execute. Hooks, class initialization, bitmap resources/packets, notifications and rendering are separate.')
(HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
