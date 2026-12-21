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
          HERE/'fake_xbox/windows.h',HERE/'fake_xbox/hal/audio.h',HERE.parent/'audio_backend_mode.h']
cmd = [str(COMPILER), '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror',
       '-I'+str(HERE/'fake_sdl'),'-I'+str(HERE/'fake_xbox'), str(inputs[0]), str(inputs[2]), '-o', str(exe)]
records=[]
executables={}
for analog_only in (0,1):
    mode_exe=output/f'audio_output_mode{analog_only}.exe'
    mode_cmd=cmd[:-1]+[str(mode_exe),f'-DEQOA_AC97_ANALOG_ONLY={analog_only}']
    compile_result = subprocess.run(mode_cmd, env=env, capture_output=True, text=True)
    (HERE/f'audio_compile_mode{analog_only}.log').write_text(compile_result.stdout+compile_result.stderr, encoding='utf-8')
    compile_result.check_returncode()
    executables[str(analog_only)]=hashlib.sha256(mode_exe.read_bytes()).hexdigest()
    for scenario in ['normal','coalesced','stall','clockwrap','one_sided','queuefail','attachfail','modefail','driverfault','midfencefault','initfail','openfail','mismatch1','mismatch2','mismatch3','mismatch4']:
        run = subprocess.run([str(mode_exe),scenario], env=env, capture_output=True, text=True)
        assert run.returncode==0,(analog_only,scenario,run.stdout,run.stderr)
        item=json.loads(run.stdout);item['analog_only']=bool(analog_only);records.append(item)
record={'status':'passed','checks':sum(r['checks'] for r in records),'scenarios':records,'model':'two hardware buffers; both enabled-output policies; pending DPC, coalesced/delayed callbacks, stalled progress, mismatched linked mode'}
record['target_execution'] = False
record['inputs'] = {p.relative_to(HERE.parent).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
record['executables_sha256'] = executables
(HERE/'audio_output_checks.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
print(json.dumps(record))
