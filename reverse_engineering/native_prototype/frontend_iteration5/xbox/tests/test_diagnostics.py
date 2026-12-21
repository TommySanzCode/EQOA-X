from pathlib import Path
import hashlib,json,os,subprocess
from PIL import Image
HERE=Path(__file__).resolve().parent;M=HERE.parents[1];out=HERE/'diagnostics_host';out.mkdir(exist_ok=True)
cxx=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(cxx.parent)+os.pathsep+env.get('PATH','')
files=[HERE/'diagnostics_test.cpp',M/'xbox/diagnostics.cpp',M/'native/renderer.cpp',M/'native/gs_math.cpp',M/'native/startup_textures.cpp',M/'assets/assets.cpp']
pins={str(p.relative_to(M)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
r=subprocess.run([str(cxx),'-O2','-std=c++17','-Wall','-Wextra','-Werror','-fno-fast-math','-ffp-contract=off',*map(str,files),'-o',str(out/'test.exe')],env=env,capture_output=True,text=True)
(out/'build.log').write_text(r.stdout+r.stderr);r.check_returncode()
r=subprocess.run([str(out/'test.exe')],cwd=out,env=env,capture_output=True,text=True)
(out/'run.log').write_text(r.stdout+r.stderr);r.check_returncode()
assert pins=={str(p.relative_to(M)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},'Test source changed during validation'
for p in out.glob('*.ppm'):Image.open(p).save(p.with_suffix('.png'))
report=json.loads(r.stdout);report['inputs']=pins
(out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
