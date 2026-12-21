from pathlib import Path
import ctypes,hashlib,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
pins={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in(Path(__file__),HERE/'timers.cpp',HERE/'timers.hpp',HERE/'boundaries.cpp',HERE.parent/'live_geometry_native/geometry.hpp')}
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',short(HERE/'timers.cpp'),short(HERE/'boundaries.cpp'),'-o',str(HERE/'boundaries.exe')],env=env,capture_output=True,text=True);(HERE/'boundaries_compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'boundaries.exe')],env=env,capture_output=True,text=True);print(r.stdout+r.stderr);r.check_returncode();assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in pins.items())
(HERE/'boundaries_verification.json').write_text(json.dumps(dict(status='passed',output=r.stdout.strip(),source_pins=pins,scope='Authored canonical timer ownership, released-reference, partial effects, failed services, reentry, shared budget/depth and field mapping assertions.'),indent=2)+'\n',encoding='utf-8',newline='\n')
