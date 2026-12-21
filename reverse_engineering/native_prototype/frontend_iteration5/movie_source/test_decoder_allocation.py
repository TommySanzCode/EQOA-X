"""Inject real malloc failures into the generic decoder's allocation unit."""
from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
UP=HERE/'decoder_vendor/libmpeg2-0.5.1'
out=HERE/'allocation_host';out.mkdir(exist_ok=True)
cc=Path('C:/msys64/mingw64/bin/gcc.exe')
env=dict(os.environ);env['PATH']=str(cc.parent)+os.pathsep+env.get('PATH','')
logs=[];objects=[];sources=[]
for name in ('alloc','header','decode','slice','motion_comp','idct','cpu_accel','cpu_state'):
    src=UP/'libmpeg2'/f'{name}.c';obj=out/f'{name}.o';objects.append(obj);sources.append(src)
    extra=['-Dmalloc=eqoa_test_malloc','-Dfree=eqoa_test_free'] if name=='alloc' else []
    r=subprocess.run([str(cc),'-std=gnu99','-O2','-fno-strict-aliasing','-I'+str(HERE/'decoder_config'),'-I'+str(UP/'include'),*extra,'-c',str(src),'-o',str(obj)],env=env,capture_output=True,text=True)
    logs.append(r.stdout+r.stderr)
    if r.returncode:raise SystemExit(r.stdout+r.stderr)
native=[HERE/'decoder_allocation_test.cpp',ROOT/'native/movie_decoder.cpp',HERE/'pss_packet.cpp'];sources+=native
exe=out/'test.exe'
r=subprocess.run([str(cc.parent/'g++.exe'),'-std=c++17','-O2','-Wall','-Wextra',*[str(p) for p in native+objects],'-o',str(exe)],env=env,capture_output=True,text=True)
logs.append(r.stdout+r.stderr);(out/'build.log').write_text('\n'.join(logs))
if r.returncode:raise SystemExit(r.stdout+r.stderr)
r=subprocess.run([str(exe),str(ROOT.parent/'front_end_fidelity/media_work/EQOA.PSS')],env=env,capture_output=True,text=True,timeout=60)
if r.returncode:raise SystemExit(r.stdout+r.stderr or str(r.returncode))
report=json.loads(r.stdout);report['pins']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
(out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout)
