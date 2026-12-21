from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;OUT=HERE/'run_log_host';OUT.mkdir(exist_ok=True)
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
sources=[HERE.parent/'run_log.cpp',HERE/'run_log_test.cpp'];exe=OUT/'test.exe'
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror',*map(str,sources),'-o',str(exe)],env=env,capture_output=True,text=True)
(OUT/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
r=subprocess.run([str(exe)],cwd=OUT,env=env,capture_output=True,text=True);(OUT/'run.log').write_text(r.stdout+r.stderr);r.check_returncode()
report=json.loads(r.stdout);report.update(target_execution=False,actual_windows_files=True,inputs={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sources+[HERE.parent/'run_log.hpp']})
(OUT/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
