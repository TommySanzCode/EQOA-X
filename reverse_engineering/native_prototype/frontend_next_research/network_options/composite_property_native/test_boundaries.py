from pathlib import Path
import hashlib,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;HOST=HERE/'host';HOST.mkdir(exist_ok=True)
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
files=[HERE/'properties.cpp',HERE/'boundaries.cpp',HERE.parent/'widget_property_lifecycle_native/properties.cpp']
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-static',*map(str,files),'-o',str(HOST/'boundaries.exe')],env=env,capture_output=True,text=True);(HOST/'boundaries_compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
r=subprocess.run([str(HOST/'boundaries.exe')],env=env,capture_output=True,text=True);(HOST/'boundaries.log').write_text(r.stdout+r.stderr)
if r.returncode:print(r.stdout+r.stderr);r.check_returncode()
report=dict(status='passed',output=r.stdout.strip(),inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in files+[Path(__file__),HERE/'properties.hpp']})
(HERE/'boundary_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout.strip())
