from pathlib import Path
import ctypes,hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
buffer=ctypes.create_unicode_buffer(32768);n=ctypes.windll.kernel32.GetShortPathNameW(str(HERE/'boundaries.cpp'),buffer,len(buffer));assert 0<n<len(buffer)
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror',buffer.value,'-o','boundaries.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=30)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'boundaries.exe')],cwd=HERE,env=env,text=True,capture_output=True,timeout=15)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();report=json.loads(r.stdout);report['source_pins']={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in (Path(__file__),HERE/'boundaries.cpp',HERE/'host.cpp',HERE/'enumeration.hpp')}
(HERE/'boundaries_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout.strip())
