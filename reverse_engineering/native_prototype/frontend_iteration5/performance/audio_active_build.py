"""Exact PCM/state comparison and bounded host benchmark; no target execution."""
from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
OLD=BASE.parent/'frontend_iteration3'
OUT=HERE/'audio_active_host'
OUT.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
cxx=Path('C:/msys64/mingw64/bin/g++.exe')
env=dict(os.environ);env['PATH']=str(cxx.parent)+os.pathsep+env.get('PATH','')
inputs=[BASE/'native/ui_audio.cpp',BASE/'native/ui_audio.hpp',BASE/'native/ui_music.cpp',BASE/'native/ui_music.hpp',
        BASE/'native/ui_audio_assets.hpp',BASE/'native/ui_audio_gaussian.hpp',BASE/'native/ui_music_data.hpp',
        OLD/'native/ui_audio.cpp',OLD/'native/ui_audio.hpp',OLD/'native/ui_music.cpp',OLD/'native/ui_music.hpp',
        OLD/'native/ui_audio_assets.hpp',OLD/'native/ui_audio_gaussian.hpp',OLD/'native/ui_music_data.hpp',
        HERE/'audio_active_test.cpp',HERE/'audio_active_baseline.cpp',Path(__file__)]
pins={str(p.relative_to(BASE.parent)):sha(p) for p in inputs}
exe=OUT/'audio_active_test.exe'
command=[str(cxx),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-fno-fast-math','-ffp-contract=off',
         str(HERE/'audio_active_test.cpp'),str(HERE/'audio_active_baseline.cpp'),str(BASE/'native/ui_audio.cpp'),str(BASE/'native/ui_music.cpp'),'-o',str(exe)]
build=subprocess.run(command,env=env,capture_output=True,text=True)
(OUT/'build.log').write_text(build.stdout+build.stderr)
build.check_returncode()
run=subprocess.run([str(exe)],env=env,capture_output=True,text=True,timeout=180)
(OUT/'stdout.jsonl').write_text(run.stdout)
(OUT/'stderr.txt').write_text(run.stderr)
run.check_returncode()
records=[json.loads(line) for line in run.stdout.splitlines()]
assert pins=={str(p.relative_to(BASE.parent)):sha(p) for p in inputs}
report={'status':'passed','records':records,'input_sha256':pins,'executable_sha256':sha(exe),
        'host_compiler':str(cxx),'host_compiler_sha256':sha(cxx),'target_execution':False,
        'limits':['Existing FRT3 PCM model preserved exactly; no new original-PS2 equivalence claim.',
                  'Host timing is not a measured Xbox frame rate. Benchmark copies/reuses fixed live-state snapshots.']}
(OUT/'results.json').write_text(json.dumps(report,indent=2)+'\n')
print(run.stdout,end='')
