from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
gxx=Path('C:/msys64/mingw64/bin/g++.exe');assert gxx.is_file()
env=os.environ.copy();env['PATH']=str(gxx.parent)+os.pathsep+env.get('PATH','')
bindir=HERE/'host_bin';bindir.mkdir(exist_ok=True);exe=bindir/'geometry_tests.exe'
cmd=[str(gxx),'-std=c++11','-O2','-Wall','-Wextra','-Werror','-Wpedantic','-static-libgcc','-static-libstdc++',
     str(BASE/'assets/assets.cpp'),str(BASE/'native/ui_geometry.cpp'),str(HERE/'geometry_tests.cpp'),'-o',str(exe)]
p=subprocess.run(cmd,env=env,text=True,capture_output=True)
(HERE/'geometry_build.json').write_text(json.dumps({'command':cmd,'returncode':p.returncode,'stderr':p.stderr},indent=2)+'\n')
assert p.returncode==0,p.stderr
p=subprocess.run([str(exe)],env=env,text=True,capture_output=True);assert p.returncode==0,(p.returncode,p.stdout,p.stderr)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report={'tests':json.loads(p.stdout),'inputs':{str(p.relative_to(BASE)):sha(p) for p in [BASE/'native/ui_geometry.hpp',BASE/'native/ui_geometry.cpp',BASE/'assets/assets.hpp',BASE/'assets/assets.cpp',HERE/'geometry_tests.cpp',HERE/'build_geometry.py']},'exe_sha256':sha(exe),
        'limits':'Authored Windows command geometry checks, not original runtime or GPU execution.'}
(HERE/'geometry_validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
