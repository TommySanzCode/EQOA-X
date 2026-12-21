"""Compare app memory primitives with byte oracles and the actual SDK source at O0."""
from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;PROJECT=HERE.parent;ROOT=PROJECT.parents[1]
out=HERE/'memory_host';out.mkdir(exist_ok=True)
cc=Path('C:/msys64/mingw64/bin/gcc.exe');env=dict(os.environ);env['PATH']=str(cc.parent)+os.pathsep+env.get('PATH','')
objects=[];logs=[];sources=[]
for name in ('memcpy','memset'):
    src=ROOT/'vendor/nxdk/lib/pdclib/functions/string'/f'{name}.c';obj=out/f'old_{name}.o';sources.append(src);objects.append(obj)
    r=subprocess.run([str(cc),'-std=c11','-O0','-fno-builtin','-D_PDCLIB_restrict=restrict','-D'+name+'=eqoa_old_'+name,'-c',str(src),'-o',str(obj)],env=env,capture_output=True,text=True);logs.append(r.stdout+r.stderr)
    if r.returncode:raise SystemExit(r.stdout+r.stderr)
src=PROJECT/'xbox/fast_memory.c';obj=out/'fast_memory.o';sources.append(src);objects.append(obj)
r=subprocess.run([str(cc),'-std=c11','-O2','-fno-builtin','-c',str(src),'-o',str(obj)],env=env,capture_output=True,text=True);logs.append(r.stdout+r.stderr)
if r.returncode:raise SystemExit(r.stdout+r.stderr)
src=HERE/'memory_test.cpp';sources.append(src);exe=out/'test.exe'
r=subprocess.run([str(cc.parent/'g++.exe'),'-std=c++17','-O2','-fno-builtin','-Wall','-Wextra',str(src),*[str(p) for p in objects],'-o',str(exe)],env=env,capture_output=True,text=True);logs.append(r.stdout+r.stderr)
(out/'build.log').write_text('\n'.join(logs))
if r.returncode:raise SystemExit(r.stdout+r.stderr)
r=subprocess.run([str(exe)],env=env,capture_output=True,text=True,timeout=60)
if r.returncode:raise SystemExit(r.stdout+r.stderr or str(r.returncode))
report=json.loads(r.stdout);report['inputs']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
(out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout)
