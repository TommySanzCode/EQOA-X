from pathlib import Path
import ctypes,hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
sources=[HERE/'draw.cpp',HERE/'draw.hpp',HERE/'boundaries.cpp',Path(__file__),HERE.parent/'live_geometry_native/geometry.hpp'];pins={str(p):sha(p)for p in sources}
def short(p):
 b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',short(HERE/'draw.cpp'),short(HERE/'boundaries.cpp'),'-o',str(HERE/'boundaries.exe')],env=env,capture_output=True,text=True);(HERE/'boundaries_compile.log').write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n');r.check_returncode()
r=subprocess.run([str(HERE/'boundaries.exe')],env=env,capture_output=True,text=True);print(r.stdout+r.stderr);r.check_returncode();assert r.stdout=='24 draw boundary assertions passed\n';assert all(sha(p)==h for p,h in pins.items())
(HERE/'boundaries_verification.json').write_text(json.dumps(dict(status='passed',assertions=24,source_pins=pins,scope='Authored failure/ownership/reentry/partial-effects and missing-service tests; controlled services are not game rendering.'),indent=2)+'\n',encoding='utf-8',newline='\n')
