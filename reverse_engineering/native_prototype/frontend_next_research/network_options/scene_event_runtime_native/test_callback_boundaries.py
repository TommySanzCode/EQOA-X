from pathlib import Path
import ctypes,hashlib,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
pins={str(p):sha(p)for p in(Path(__file__),HERE/'callbacks.cpp',HERE/'callbacks.hpp',HERE/'callback_boundaries.cpp',HERE.parent/'live_geometry_native/geometry.hpp')};env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',short(HERE/'callbacks.cpp'),short(HERE/'callback_boundaries.cpp'),'-o',str(HERE/'callback_boundaries.exe')],env=env,capture_output=True,text=True);(HERE/'callback_boundaries_compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'callback_boundaries.exe')],env=env,capture_output=True,text=True);print(r.stdout+r.stderr);r.check_returncode();assert all(sha(p)==h for p,h in pins.items())
(HERE/'callback_boundaries_verification.json').write_text(json.dumps(dict(status='passed',output=r.stdout.strip(),source_pins=pins,scope='Authored callback ownership, full64 arguments, missing/failed services, live mutation, released storage, resource reentry, shared budget/depth and mapping checks.'),indent=2)+'\n',encoding='utf-8',newline='\n')
