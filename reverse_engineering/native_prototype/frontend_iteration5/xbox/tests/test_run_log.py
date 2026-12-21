from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;OUT=HERE/'run_log_host';OUT.mkdir(exist_ok=True)
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
sources=[HERE.parent/'run_log.cpp',HERE.parent/'nt_file_api.cpp',HERE/'run_log_test.cpp'];exe=OUT/'test.exe'
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror',*map(str,sources),'-o',str(exe)],env=env,capture_output=True,text=True)
(OUT/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
r=subprocess.run([str(exe)],cwd=OUT,env=env,capture_output=True,text=True);(OUT/'run.log').write_text(r.stdout+r.stderr);r.check_returncode()
report=json.loads(r.stdout);report.update(target_execution=False,actual_windows_files=True,inputs={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sources+[HERE.parent/'run_log.hpp']})
paths_exe=OUT/'paths.exe'
paths_sources=[HERE.parent/'game_paths.cpp',HERE/'game_paths_test.cpp']
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror',*map(str,paths_sources),'-o',str(paths_exe)],env=env,capture_output=True,text=True)
(OUT/'paths_compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
r=subprocess.run([str(paths_exe)],env=env,capture_output=True,text=True);(OUT/'paths_run.log').write_text(r.stdout+r.stderr);r.check_returncode()
report['path_checks']=json.loads(r.stdout)
report['inputs'].update({p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in paths_sources+[HERE.parent/'game_paths.hpp']})
failure_exe=OUT/'failures.exe';failure_sources=[HERE.parent/'run_log.cpp',HERE.parent/'game_paths.cpp',HERE/'run_log_failure_test.cpp']
r=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-DXBOX','-I'+str(HERE/'fake_log'),*map(str,failure_sources),'-o',str(failure_exe)],env=env,capture_output=True,text=True)
(OUT/'failure_compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
r=subprocess.run([str(failure_exe)],env=env,capture_output=True,text=True);(OUT/'failure_run.log').write_text(r.stdout+r.stderr);r.check_returncode()
report['failure_checks']=json.loads(r.stdout)
report['inputs'].update({str(p.relative_to(HERE.parent)):hashlib.sha256(p.read_bytes()).hexdigest()for p in failure_sources+[HERE/'fake_log/windows.h',HERE/'fake_log/xboxkrnl/xboxkrnl.h']})
(OUT/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
