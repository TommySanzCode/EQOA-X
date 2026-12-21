from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','boundaries.cpp','-o','boundaries.exe'],cwd=HERE,env=env,text=True,capture_output=True,timeout=30)
(HERE/'boundaries_compile.log').write_text(r.stdout+r.stderr)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();r=subprocess.run([str(HERE/'boundaries.exe')],env=env,text=True,capture_output=True,timeout=15);(HERE/'boundaries_execution.log').write_text(r.stdout+r.stderr)
if r.returncode:print(r.stdout+r.stderr)
r.check_returncode();report=json.loads(r.stdout);assert report['status']=='passed' and report['assertions']>=45
report['source_pins']={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),HERE/'readers.hpp',HERE/'paths.hpp',HERE/'reader_host.cpp',HERE/'boundaries.cpp')}
(HERE/'boundaries_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout.strip())
