from pathlib import Path
import ctypes,hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
def short(p):
    b=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(p),b,len(b));assert 0<n<len(b);return b.value
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',short(HERE/'transaction.cpp'),short(HERE/'boundaries.cpp'),'-o','boundaries.exe'],cwd=HERE,env=env,capture_output=True,text=True,timeout=30)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'boundaries.exe')],cwd=HERE,env=env,text=True,capture_output=True,timeout=15)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();report=json.loads(r.stdout);report['source_pins']={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in (Path(__file__),HERE/'transaction.hpp',HERE/'transaction.cpp',HERE/'boundaries.cpp')}
(HERE/'boundaries_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout.strip())
