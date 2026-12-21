from pathlib import Path
import ctypes,hashlib,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
r=json.loads((HERE/'verification.json').read_text());units=[Path(p)for p in r['production_sources']if Path(p)!=HERE/'fixture.cpp'];pins={str(p):sha(p)for p in units+[HERE/'test_direct.cpp',HERE/'fixture.cpp',HERE/'owner.hpp',Path(__file__)]}
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
c=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',*map(short,units),short(HERE/'test_direct.cpp'),'-o',str(HOST/'direct.exe')],env=env,capture_output=True,text=True,timeout=120)
(HOST/'direct_compile.log').write_text(c.stdout+c.stderr,encoding='utf-8',newline='\n')
if c.returncode:print(c.stdout+c.stderr)
c.check_returncode();outputs=[]
for name in('JAPANESE','EUROPEAN'):
 args=[str(HOST/'direct.exe'),str(BASE/'font_recovery/assets'/f'{name}.PF'),str(BASE/'scene_bitmap_runtime_native/host/ellipsis.bin'),str(BASE/'scene_bitmap_runtime_native/host/scene_resources.bin'),str(BASE/'scene_bitmap_runtime_native/host/common_icons.rgba'),str(HOST/f'direct_{name}.bin')]
 for p in args[1:5]:pins[p]=sha(p)
 c=subprocess.run(args,env=env,capture_output=True,text=True,timeout=30);print(name,c.stdout+c.stderr);c.check_returncode();outputs.append(dict(font=name,path=args[-1],bytes=Path(args[-1]).stat().st_size,sha256=sha(args[-1])))
assert all(sha(p)==h for p,h in pins.items())
(HERE/'direct_verification.json').write_text(json.dumps(dict(status='passed',retained_graph_cases=24,source_pins=pins,outputs=outputs,scope='Authored paint calls on actual retained graph and live font color/cache. Two invalid bindings, missing/unterminated text and sticky failures; original-instruction comparisons recorded separately.'),indent=2)+'\n',encoding='utf-8',newline='\n')
