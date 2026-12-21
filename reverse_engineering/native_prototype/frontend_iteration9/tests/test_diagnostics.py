from pathlib import Path
import hashlib,json,os,subprocess,time
HERE=Path(__file__).resolve().parent;PROJECT=HERE.parent
out=HERE/'diagnostics_host';out.mkdir(exist_ok=True)
sources=[HERE/'diagnostics_test.cpp',PROJECT/'xbox/run_log.cpp',PROJECT/'xbox/nt_file_api.cpp']
compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
command=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',*[str(p)for p in sources],'-o',str(out/'test.exe')]
build=subprocess.run(command,env=env,capture_output=True,text=True);(out/'compile.log').write_text(build.stdout+build.stderr);print(build.stderr);build.check_returncode()
run=subprocess.run([str(out/'test.exe'),str(out/f'run_{time.time_ns()}.txt')],env=env,capture_output=True,text=True,timeout=30)
(out/'run.log').write_text(run.stdout+run.stderr);print(run.stdout+run.stderr);run.check_returncode()
(out/'verification.json').write_text(json.dumps({'status':'passed','source_sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in sources},'actual_windows_files':True,'xbox_execution':False},indent=2)+'\n')
