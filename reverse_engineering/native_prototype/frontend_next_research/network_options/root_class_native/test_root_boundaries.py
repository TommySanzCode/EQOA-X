from pathlib import Path
import hashlib,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;HOST=HERE/'host_root';HOST.mkdir(exist_ok=True)
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
cmd=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-static',str(HERE/'root.cpp'),str(HERE/'root_boundaries.cpp'),str(BASE/'live_geometry_native/geometry.cpp'),'-o',str(HOST/'boundaries.exe')]
r=subprocess.run(cmd,env=env,capture_output=True,text=True);(HOST/'boundaries_compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
r=subprocess.run([str(HOST/'boundaries.exe'),str(HOST/'inputs.bin')],env=env,capture_output=True,text=True);(HOST/'boundaries.log').write_text(r.stdout+r.stderr);r.check_returncode()
files=[Path(__file__),HERE/'root.hpp',HERE/'root.cpp',HERE/'root_boundaries.cpp',HOST/'inputs.bin',BASE/'live_geometry_native/geometry.cpp']
report=dict(status='passed',output=r.stdout.strip(),inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in files})
(HOST/'boundaries_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout.strip())
