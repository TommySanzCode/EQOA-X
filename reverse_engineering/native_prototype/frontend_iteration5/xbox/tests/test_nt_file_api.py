from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;OUT=HERE/'nt_file_host';OUT.mkdir(exist_ok=True)
sources=[HERE.parent/'nt_file_api.cpp',HERE/'nt_file_api_test.cpp']
pins=sources+[HERE.parent/'nt_file_api.hpp',HERE/'fake_nt/windows.h',HERE/'fake_nt/xboxkrnl/xboxkrnl.h']
env=os.environ.copy();env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
cmd=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-DXBOX','-I'+str(HERE/'fake_nt'),*map(str,sources),'-o',str(OUT/'test.exe')]
compiled=subprocess.run(cmd,env=env,capture_output=True,text=True);(OUT/'build.log').write_text(compiled.stdout+compiled.stderr);compiled.check_returncode()
run=subprocess.run([str(OUT/'test.exe')],env=env,capture_output=True,text=True);(OUT/'run.log').write_text(run.stdout+run.stderr);run.check_returncode()
report=json.loads(run.stdout);report['inputs']={str(p.relative_to(HERE.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in pins}
(OUT/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
