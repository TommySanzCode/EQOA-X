"""Host tests of the draft protocol; no Xbox, network or source PS2 execution."""
from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
compiler=Path('C:/msys64/mingw64/bin/g++.exe')
native=HERE.parents[1]/'frontend_iteration5/native'
env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
out=HERE/'bin';out.mkdir(exist_ok=True);exe=out/'handoff_test.exe'
inputs=[HERE/'handoff_test.cpp',HERE/'network_handoff.hpp',native/'fade.hpp',native/'fade.cpp',
        HERE.parents[1]/'front_end_fidelity/native/title_input.hpp',Path(__file__)]
cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-ffp-contract=off',str(inputs[0]),str(native/'fade.cpp'),'-o',str(exe)]
build=subprocess.run(cmd,env=env,capture_output=True,text=True)
(HERE/'compile.log').write_text(build.stdout+build.stderr);build.check_returncode()
run=subprocess.run([str(exe)],env=env,capture_output=True,text=True);run.check_returncode()
result=json.loads(run.stdout)
result['scope']='Host pure controller tests; no PS2 execution, real launch, teardown, configuration, network or login services.'
result['inputs']=[dict(path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in inputs]
result['executable_sha256']=hashlib.sha256(exe.read_bytes()).hexdigest()
(HERE/'handoff_checks.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
