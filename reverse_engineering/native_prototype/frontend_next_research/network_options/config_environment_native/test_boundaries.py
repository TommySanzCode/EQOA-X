from pathlib import Path
import hashlib,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
command=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-static-libgcc','-static-libstdc++','-I../config_grammar_native','-I../config_callbacks_native','boundaries.cpp','../config_loader_native/loader.cpp','-o','boundaries.exe']
r=subprocess.run(command,cwd=HERE,env=env,text=True,capture_output=True,timeout=120);(HERE/'boundaries_compile.log').write_text(r.stdout+r.stderr)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode()
r=subprocess.run([str(HERE/'boundaries.exe')],env=env,text=True,capture_output=True,timeout=10);(HERE/'boundaries_execution.log').write_text(r.stdout+r.stderr)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();report=json.loads(r.stdout);assert report['status']=='passed' and report['assertions']>=20
report['source_pins']={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (HERE/'environment.hpp',HERE.parent/'config_grammar_native/original_tables.hpp',HERE.parent/'config_loader_native/loader.cpp',HERE/'boundaries.cpp',Path(__file__))}
(HERE/'boundaries_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout.strip())
