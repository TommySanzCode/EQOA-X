from pathlib import Path
import hashlib,json,os,subprocess,time
from PIL import Image
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
out=HERE/'playback_host';out.mkdir(exist_ok=True)
c=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(c.parent)+os.pathsep+env.get('PATH','')
files=[HERE/'playback_test.cpp',ROOT/'native/movie_stream.cpp',ROOT/'native/movie_decoder.cpp',HERE/'pss_packet.cpp',ROOT/'xbox/movie_player.cpp',HERE/'color_evidence/ipu_color.cpp',HERE/'audio_evidence/movie_audio.cpp']
objects=[HERE/'decoder_host'/f'{name}.o' for name in ('alloc','header','decode','slice','motion_comp','idct','cpu_accel','cpu_state','fast_memory')]
exe=out/'test.exe'
r=subprocess.run([str(c),'-std=c++17','-O2','-Wall','-Wextra','-Werror',*[str(p) for p in files],*[str(p) for p in objects],'-o',str(exe)],env=env,capture_output=True,text=True)
(out/'build.log').write_text(r.stdout+r.stderr);r.check_returncode()
pcm=ROOT.parent/'frontend_iteration2/movie_source/original_movie_interleaved.pcm'
assert hashlib.sha256(pcm.read_bytes()).hexdigest()=='70a6bba5ae83df3e29da854a1184ec20393a7f1a3c29a534d556b1736757ccd8'
start=time.monotonic();r=subprocess.run([str(exe),str(ROOT.parent/'front_end_fidelity/media_work/EQOA.PSS'),str(pcm)],env=env,cwd=out,capture_output=True,text=True)
print(r.stdout+r.stderr);r.check_returncode()
report=json.loads(r.stdout);report['host_harness_elapsed_seconds']=time.monotonic()-start
report['inputs']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
(out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
for p in out.glob('*.ppm'):Image.open(p).save(ROOT/'previews'/(p.stem+'.png'))
