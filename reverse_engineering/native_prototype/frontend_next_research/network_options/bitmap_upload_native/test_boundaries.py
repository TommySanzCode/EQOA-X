from pathlib import Path
import ctypes,hashlib,json,os,re,subprocess
HERE=Path(__file__).resolve().parent;HOST=HERE/'host';HOST.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
pins={str(p):sha(p)for p in(Path(__file__),HERE/'upload.cpp',HERE/'upload.hpp',HERE/'bridge.cpp',HERE/'boundaries.cpp')}
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',short(HERE/'upload.cpp'),short(HERE/'boundaries.cpp'),'-o',str(HOST/'boundaries.exe')],env=env,capture_output=True,text=True);(HOST/'boundaries_compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n')
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HOST/'boundaries.exe')],env=env,capture_output=True,text=True);print(r.stdout+r.stderr);r.check_returncode();m=re.fullmatch(r'(\d+) Bitmap upload boundary assertions passed\n',r.stdout);assert m and int(m[1])>=20 and all(sha(p)==h for p,h in pins.items())
(HERE/'boundaries_verification.json').write_text(json.dumps(dict(status='passed',assertions=int(m[1]),source_pins=pins,scope='Actual outer paint owner: real native service failures at each stage, committed prefix, sticky first error, reentry, missing services, unsupported entry, short/wrapped spans and aliases. These are native failure boundaries, not invented original success.'),indent=2)+'\n',encoding='utf-8',newline='\n')
