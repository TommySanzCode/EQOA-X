import hashlib,json,os,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
compiler=Path('C:/msys64/mingw64/bin/g++.exe')
env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
(HERE/'bin').mkdir(exist_ok=True)
exe=HERE/'bin/presentation_test.exe'
sources=[HERE.parent/'presentation.cpp',HERE.parent/'presentation.hpp',HERE/'presentation_test.cpp']+list((HERE/'fake_video').rglob('*.h'))
cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-I'+str(HERE/'fake_video'),str(sources[0]),str(sources[2]),'-o',str(exe)]
result=subprocess.run(cmd,env=env,capture_output=True,text=True)
(HERE/'presentation_compile.log').write_text(result.stdout+result.stderr,encoding='utf-8');result.check_returncode()
run=subprocess.run([str(exe)],env=env,capture_output=True,text=True,check=True)
record=json.loads(run.stdout);record['target_execution']=False
record['inputs']={p.relative_to(HERE.parent).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
record['executable_sha256']=hashlib.sha256(exe.read_bytes()).hexdigest()
(HERE/'presentation_checks.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
print(json.dumps(record))
