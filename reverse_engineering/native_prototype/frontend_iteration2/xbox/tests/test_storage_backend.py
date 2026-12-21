import hashlib,json,os,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
compiler=Path('C:/msys64/mingw64/bin/g++.exe')
env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
(HERE/'bin').mkdir(exist_ok=True)
exe=HERE/'bin/storage_backend_test.exe'
inputs=[HERE.parent/'storage.cpp',HERE.parent/'storage.hpp',HERE.parent.parent/'native/storage_io.hpp',HERE/'storage_backend_test.cpp',HERE/'fake_storage/windows.h']
cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-DXBOX','-I'+str(HERE/'fake_storage'),str(inputs[0]),str(inputs[3]),'-o',str(exe)]
r=subprocess.run(cmd,env=env,capture_output=True,text=True)
(HERE/'storage_backend_compile.log').write_text(r.stdout+r.stderr,encoding='utf-8');r.check_returncode()
r=subprocess.run([str(exe)],env=env,capture_output=True,text=True,check=True)
record=json.loads(r.stdout);record['target_execution']=False
record['inputs']={os.path.relpath(p,HERE.parent).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
record['executable_sha256']=hashlib.sha256(exe.read_bytes()).hexdigest()
(HERE/'storage_backend_checks.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
print(json.dumps(record))
