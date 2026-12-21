"""Exhaustive byte CSC and all-original-frame differential test; host only."""
from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;M=HERE.parents[1];PREVIOUS=M.parent/'frontend_iteration3'
out=HERE/'host';out.mkdir(exist_ok=True)
cc=Path('C:/msys64/mingw64/bin/gcc.exe');env=dict(os.environ);env['PATH']=str(cc.parent)+os.pathsep+env.get('PATH','')
up=M/'movie_source/decoder_vendor/libmpeg2-0.5.1';objects=[];inputs=[];log=[]
for name in ('alloc','header','decode','slice','motion_comp','idct','cpu_accel','cpu_state'):
    src=up/'libmpeg2'/f'{name}.c';obj=out/f'{name}.o';objects.append(obj);inputs.append(src)
    r=subprocess.run([str(cc),'-O2','-std=gnu99','-fno-strict-aliasing','-I'+str(M/'movie_source/decoder_config'),'-I'+str(up/'include'),'-c',str(src),'-o',str(obj)],env=env,capture_output=True,text=True)
    log.append(r.stdout+r.stderr)
    if r.returncode:(out/'build.log').write_text('\n'.join(log));raise SystemExit(r.stderr)
sources=[HERE/'frame_csc_test.cpp',M/'native/movie_color_frame.cpp',PREVIOUS/'movie_source/color_evidence/ipu_color.cpp',M/'native/movie_stream.cpp',M/'native/movie_decoder.cpp',M/'movie_source/pss_packet.cpp']
inputs+=sources+[M/'native/movie_color_frame.hpp',M/'movie_source/decoder_config/config.h']
pins={str(p.relative_to(M.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
exe=out/'test.exe';r=subprocess.run([str(cc.parent/'g++.exe'),'-O2','-std=c++17','-Wall','-Wextra','-Werror','-fno-fast-math','-ffp-contract=off',*map(str,sources+objects),'-o',str(exe)],env=env,capture_output=True,text=True)
log.append(r.stdout+r.stderr);(out/'build.log').write_text('\n'.join(log));r.check_returncode()
media=M.parent/'front_end_fidelity/media_work/EQOA.PSS'
r=subprocess.run([str(exe),str(media),str(out/'frames.csv')],env=env,capture_output=True,text=True,timeout=240)
(out/'run.log').write_text(r.stdout+r.stderr);r.check_returncode()
assert pins=={str(p.relative_to(M.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},'Sources changed during test'
result=json.loads(r.stdout);result.update(inputs=pins,media_sha256=hashlib.sha256(media.read_bytes()).hexdigest(),frame_crcs_sha256=hashlib.sha256((out/'frames.csv').read_bytes()).hexdigest())
(out/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
