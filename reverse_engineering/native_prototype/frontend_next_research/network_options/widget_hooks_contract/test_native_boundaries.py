from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','');out=HERE/'boundary_host';out.mkdir(exist_ok=True)
files=[HERE/'native_boundaries.cpp',BASE/'widget_hooks_native/hooks.cpp',BASE/'callback_lists_native/callbacks.cpp']
cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-static-libgcc','-static-libstdc++',*[str(p)for p in files],'-o',str(out/'boundaries.exe')]
r=subprocess.run(cmd,env=env,text=True,capture_output=True);(out/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
r=subprocess.run([str(out/'boundaries.exe')],env=env,text=True,capture_output=True);(out/'run.log').write_text(r.stdout+r.stderr);r.check_returncode();result=json.loads(r.stdout);assert result['failures']==0
pins={str(p):sha(p)for p in files+[Path(__file__),HERE/'driver.cpp',BASE/'widget_hooks_native/hooks.hpp',BASE/'callback_lists_native/callbacks.hpp']}
report=dict(status='passed',**result,source_pins=pins,scope='Native service-failure/reentry prefixes, required inputs, image/display ownership and source sentinel invariants. Original word comparisons are separate.')
(HERE/'boundary_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='source_pins'}))
