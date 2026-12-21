"""Compile actual Xbox pad adapter against controlled USB/kernel completions."""
from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent.parent;OUT=HERE/'pad_freshness_host';OUT.mkdir(exist_ok=True)
sources=[HERE/'pad_freshness_test.cpp',HERE.parent/'xbox_pad.cpp']
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');exe=OUT/'test.exe'
cmd=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-I'+str(HERE/'fake_pad'),*map(str,sources),'-o',str(exe)]
r=subprocess.run(cmd,env=env,capture_output=True,text=True);(OUT/'build.log').write_text(r.stdout+r.stderr);r.check_returncode()
r=subprocess.run([str(exe)],env=env,capture_output=True,text=True);(OUT/'run.log').write_text(r.stdout+r.stderr);r.check_returncode()
inputs=sources+[HERE.parent/'xbox_pad.hpp',HERE.parent/'platform_input.hpp',*sorted((HERE/'fake_pad').glob('*.h'))]
result=json.loads(r.stdout);result.update(target_execution=False,inputs={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs})
(OUT/'verification.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
