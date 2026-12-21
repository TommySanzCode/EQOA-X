from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
out=HERE/'decoder_host';out.mkdir(exist_ok=True)
compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
files=[HERE/'stream_test.cpp',ROOT/'native/movie_stream.cpp',ROOT/'native/movie_decoder.cpp',HERE/'pss_packet.cpp']
objects=[out/f'{name}.o' for name in ('alloc','header','decode','slice','motion_comp','idct','cpu_accel','cpu_state','fast_memory')]
exe=out/'stream_test.exe'
r=subprocess.run([str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror',*[str(p) for p in files],*[str(p) for p in objects],'-o',str(exe)],env=env,capture_output=True,text=True)
(out/'stream_build.log').write_text(r.stdout+r.stderr);r.check_returncode()
pcm=out/'stream_audio.pcm'
r=subprocess.run([str(exe),str(ROOT.parent/'front_end_fidelity/media_work/EQOA.PSS'),str(out/'frames.csv'),str(pcm)],env=env,capture_output=True,text=True)
print(r.stdout+r.stderr);r.check_returncode()
report=json.loads(r.stdout);digest=hashlib.sha256(pcm.read_bytes()).hexdigest()
assert digest=='70a6bba5ae83df3e29da854a1184ec20393a7f1a3c29a534d556b1736757ccd8'
report['full_pcm_matches_independent_ffmpeg']=True;report['pcm_sha256']=digest
report['source_pins']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [*files,ROOT/'native/movie_stream.hpp']}
(out/'stream_verification.json').write_text(json.dumps(report,indent=2)+'\n')
