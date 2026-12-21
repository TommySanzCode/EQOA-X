from pathlib import Path
import ctypes,hashlib,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
units=[HERE/'pump.cpp',BASE/'root_pointer_native/pointer.cpp',BASE/'live_geometry_native/geometry.cpp',BASE/'hit_dispatch_contract/native/hit.cpp'];pins={str(p):sha(p)for p in(*units,HERE/'pump.hpp',HERE/'boundaries.cpp',Path(__file__),BASE/'root_pointer_native/pointer.hpp',BASE/'live_geometry_native/geometry.hpp')};env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',*map(short,units),short(HERE/'boundaries.cpp'),'-o',str(HERE/'boundaries.exe')],env=env,capture_output=True,text=True);(HERE/'boundaries_compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'boundaries.exe')],env=env,capture_output=True,text=True);print(r.stdout+r.stderr);r.check_returncode();assert all(sha(p)==h for p,h in pins.items())
(HERE/'boundaries_verification.json').write_text(json.dumps(dict(status='passed',output=r.stdout.strip(),source_pins=pins,scope='Authored service-boundary checks, not a supplied real timer/leaf/action. Tests pointer commitment before timers, one enabled read, reentry, popped-slot retargeting during cancellation, literal-null callbacks, missing services and native ownership.'),indent=2)+'\n',encoding='utf-8',newline='\n')
