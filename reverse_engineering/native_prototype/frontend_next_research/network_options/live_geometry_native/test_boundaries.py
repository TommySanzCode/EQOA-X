from pathlib import Path
import json,os,subprocess,sys
sys.dont_write_bytecode=True
import source
HERE=Path(__file__).resolve().parent;HOST=HERE/'host';HOST.mkdir(exist_ok=True)
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-static-libgcc','-static-libstdc++',str(HERE/'geometry.cpp'),str(HERE/'boundaries.cpp'),'-o',str(HOST/'boundaries.exe')],capture_output=True,text=True,env=env)
(HOST/'boundaries_compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
r=subprocess.run([str(HOST/'boundaries.exe')],capture_output=True,text=True,env=env);(HOST/'boundaries.log').write_text(r.stdout+r.stderr);r.check_returncode()
report=dict(status='passed',output=r.stdout.strip(),inputs={str(p):source.sha(p)for p in(HERE/'geometry.hpp',HERE/'geometry.cpp',HERE/'boundaries.cpp',Path(__file__))})
(HERE/'boundary_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout.strip())
