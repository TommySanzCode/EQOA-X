"""Value transaction and actual-counter delivery contracts; no emulator claim."""
import hashlib,json,os,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
out=HERE/'battle_hooks_host';out.mkdir(exist_ok=True)
sources=[HERE/'battle_hooks_test.cpp']
headers=[HERE.parent/'battle_clock.hpp',HERE.parent/'audio_transaction.hpp']
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
build=subprocess.run(['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror',
    *map(str,sources),'-o',str(out/'test.exe')],env=env,capture_output=True,text=True)
(out/'build.log').write_text(build.stdout+build.stderr);build.check_returncode()
run=subprocess.run([str(out/'test.exe')],env=env,capture_output=True,text=True);run.check_returncode()
report=json.loads(run.stdout);report['target_executed']=False
report['source_pins']={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [*sources,*headers]}
(out/'verification.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
