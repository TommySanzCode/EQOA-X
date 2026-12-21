"""Differential PCM and full-state proof against the sealed FRT2 mixer."""
from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
out=HERE/'audio_host';out.mkdir(exist_ok=True)
cxx=Path('C:/msys64/mingw64/bin/g++.exe')
env=dict(os.environ);env['PATH']=str(cxx.parent)+os.pathsep+env.get('PATH','')
sources=[HERE/'audio_idle_test.cpp',HERE/'audio_baseline.cpp',ROOT/'native/ui_audio.cpp',ROOT/'native/ui_music.cpp']
exe=out/'audio_idle_test.exe'
r=subprocess.run([str(cxx),'-std=c++17','-O2','-Wall','-Wextra','-fno-fast-math','-ffp-contract=off',*[str(p) for p in sources],'-o',str(exe)],env=env,capture_output=True,text=True)
(out/'build.log').write_text(r.stdout+r.stderr)
if r.returncode:raise SystemExit(r.stdout+r.stderr)
r=subprocess.run([str(exe)],env=env,capture_output=True,text=True,timeout=60)
if r.returncode:raise SystemExit(r.stdout+r.stderr or str(r.returncode))
report=json.loads(r.stdout)
report['pins']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
(out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(r.stdout)
