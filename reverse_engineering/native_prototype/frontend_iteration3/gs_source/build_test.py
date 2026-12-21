from pathlib import Path
import subprocess,json,hashlib,os
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
compiler=Path('C:/msys64/mingw64/bin/g++.exe')
env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
cmd=[str(compiler),'-std=c++11','-O2','-Wall','-Wextra','-Werror','-ffp-contract=off',str(BASE/'gs_math_test.cpp'),str(BASE/'native/gs_math.cpp'),'-o',str(HERE/'gs_math_test.exe')]
r=subprocess.run(cmd,capture_output=True,text=True,env=env);assert r.returncode==0,(r.returncode,r.stdout+r.stderr)
r=subprocess.run([str(HERE/'gs_math_test.exe')],capture_output=True,text=True,env=env);assert r.returncode==0,(r.returncode,r.stdout+r.stderr)
files=[BASE/'native/gs_math.hpp',BASE/'native/gs_math.cpp',BASE/'gs_math_test.cpp',HERE/'gs_math_test.exe',Path(__file__)]
report={'schema':'eqoa_gs_math_host_tests_v1','status':'PASS','stdout':r.stdout.strip(),'compiler':str(compiler),'compiler_sha256':hashlib.sha256(compiler.read_bytes()).hexdigest(),'command':cmd,'files':{str(p.relative_to(BASE)):{'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'size':p.stat().st_size} for p in files},'scope':'Windows host scalar tests only. No original PS2/VU/GS or Xbox target execution.'}
(HERE/'tests.json').write_text(json.dumps(report,indent=2)+'\n')
print(r.stdout.strip())
