"""Compile portable transport against a controlled SDL queue; never opens audio."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
COMPILER = Path('C:/msys64/mingw64/bin/g++.exe')
env = dict(os.environ)
env['PATH'] = str(COMPILER.parent) + os.pathsep + env.get('PATH', '')
output = HERE / 'bin'
output.mkdir(exist_ok=True)
exe = output / 'audio_output_test.exe'
inputs = [HERE.parent/'audio_output.cpp', HERE.parent/'audio_output.hpp',
          HERE/'audio_output_test.cpp', HERE/'fake_sdl/SDL.h',HERE.parent/'audio_completion.hpp',
          HERE/'fake_xbox/windows.h',HERE/'fake_xbox/hal/audio.h']
cmd = [str(COMPILER), '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror',
       '-I'+str(HERE/'fake_sdl'),'-I'+str(HERE/'fake_xbox'), str(inputs[0]), str(inputs[2]), '-o', str(exe)]
compile_result = subprocess.run(cmd, env=env, capture_output=True, text=True)
(HERE/'compile.log').write_text(compile_result.stdout+compile_result.stderr, encoding='utf-8')
compile_result.check_returncode()
records=[]
for scenario in ['normal','coalesced','stall','clockwrap','one_sided','queuefail','attachfail','initfail','openfail','mismatch1','mismatch2','mismatch3','mismatch4']:
    run = subprocess.run([str(exe),scenario], env=env, capture_output=True, text=True)
    assert run.returncode==0,(scenario,run.stdout,run.stderr)
    records.append(json.loads(run.stdout))
record={'status':'passed','checks':sum(r['checks'] for r in records),'scenarios':records,'model':'two hardware buffers, pending DPC, coalesced/delayed callbacks, stalled progress'}
record['target_execution'] = False
record['inputs'] = {p.relative_to(HERE.parent).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
record['executable_sha256'] = hashlib.sha256(exe.read_bytes()).hexdigest()
(HERE/'audio_output_checks.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
print(json.dumps(record))
