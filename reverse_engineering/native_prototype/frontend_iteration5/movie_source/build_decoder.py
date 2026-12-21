from pathlib import Path
import hashlib,json,os,subprocess,time,sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT));import host_memory
UP=HERE/'decoder_vendor/libmpeg2-0.5.1'
UNITS=['alloc','header','decode','slice','motion_comp','idct','cpu_accel','cpu_state']
def main():
    out=HERE/'decoder_host';out.mkdir(exist_ok=True);c=Path('C:/msys64/mingw64/bin/gcc.exe');env=os.environ.copy();env['PATH']=str(c.parent)+os.pathsep+env.get('PATH','')
    files=[];objects=[];logs=[]
    objects.append(host_memory.build(out,env));files.append(ROOT/'xbox/fast_memory.c')
    for name in UNITS:
        src=UP/'libmpeg2'/f'{name}.c';obj=out/f'{name}.o';files.append(src);objects.append(obj)
        r=subprocess.run([str(c),'-std=gnu99','-O2','-fno-strict-aliasing','-I'+str(HERE/'decoder_config'),'-I'+str(UP/'include'),'-c',str(src),'-o',str(obj)],env=env,capture_output=True,text=True);logs.append(r.stdout+r.stderr)
        if r.returncode:(out/'build.log').write_text('\n'.join(logs));raise SystemExit(r.stderr)
    native=[HERE/'decoder_test.cpp',ROOT/'native/movie_decoder.cpp',HERE/'pss_packet.cpp'];files+=native
    exe=out/'decoder_test.exe';r=subprocess.run([str(c.parent/'g++.exe'),'-std=c++17','-O2','-Wall','-Wextra',*[str(f) for f in native],*[str(p) for p in objects],'-o',str(exe)],env=env,capture_output=True,text=True);logs.append(r.stdout+r.stderr);(out/'build.log').write_text('\n'.join(logs))
    if r.returncode:raise SystemExit(r.stderr)
    start=time.monotonic();r=subprocess.run([str(exe),str(ROOT.parent/'front_end_fidelity/media_work/EQOA.PSS'),str(out/'frames.csv'),str(out/'first60.yuv')],env=env,capture_output=True,text=True);print(r.stdout+r.stderr)
    if r.returncode:raise SystemExit(r.returncode)
    result=json.loads(r.stdout);result['decode_seconds']=time.monotonic()-start;result['pins']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [*files,ROOT/'native/movie_decoder.hpp',HERE/'decoder_config/config.h']};(out/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
