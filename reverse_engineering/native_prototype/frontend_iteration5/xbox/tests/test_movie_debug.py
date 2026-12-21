"""Verify exact 64-bit output while permitting only %s at the kernel boundary."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
compiler=Path('C:/msys64/mingw64/bin/g++.exe')
env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
out=HERE/'bin';out.mkdir(exist_ok=True);exe=out/'movie_debug_test.exe'
inputs=[HERE/'movie_debug_test.cpp',HERE.parent/'movie_debug.hpp',HERE.parent/'movie_player.hpp',
        HERE/'fake_movie/windows.h',HERE/'fake_storage/windows.h']
cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-I'+str(HERE/'fake_movie'),str(inputs[0]),'-o',str(exe)]
built=subprocess.run(cmd,env=env,capture_output=True,text=True)
(HERE/'movie_debug_compile.log').write_text(built.stdout+built.stderr,encoding='utf-8');built.check_returncode()
run=subprocess.run([str(exe)],env=env,capture_output=True,text=True);run.check_returncode()
result=json.loads(run.stdout)
result['inputs']={str(p.resolve()):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs+[Path(__file__)]}
result['executable_sha256']=hashlib.sha256(exe.read_bytes()).hexdigest()
result['scope']='Host CRT formatting and strict mock kernel boundary; actual Xbox kernel formatting is not executed.'
(HERE/'movie_debug_checks.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,indent=2))
