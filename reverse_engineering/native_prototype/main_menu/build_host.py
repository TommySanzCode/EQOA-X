"""Compile and exercise the same portable menu renderer used by the Xbox XBE."""
import hashlib,json,os,subprocess,time
from pathlib import Path
from PIL import Image
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    (HERE/'host_bin').mkdir(exist_ok=True);(HERE/'previews').mkdir(exist_ok=True)
    cmd=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror','-static','host_preview.cpp','menu_render.cpp','-o','host_bin/menu_preview.exe']
    env=os.environ.copy();env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
    start=time.time();r=subprocess.run(cmd,cwd=HERE,env=env,capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
    (HERE/'host_build.log').write_text(r.stdout+r.stderr)
    if r.returncode:raise SystemExit('Compiler exit %d: %s'%(r.returncode,r.stderr))
    result=subprocess.run([str(HERE/'host_bin/menu_preview.exe')],cwd=HERE,capture_output=True,text=True,check=True)
    frames=[]
    for p in sorted((HERE/'previews').glob('*.ppm')):
        im=Image.open(p);dest=p.with_suffix('.png');im.save(dest)
        frames.append({'path':str(dest.relative_to(HERE)),'sha256':sha(dest),'size':list(im.size)})
    report={'command':cmd,'elapsed_seconds':round(time.time()-start,3),'result':result.stdout.strip(),'source_sha256':{str(p.relative_to(HERE)):sha(p) for p in [HERE/'menu_core.hpp',HERE/'menu_render.cpp',HERE/'menu_render.hpp',HERE/'assets/menu_assets.hpp',HERE/'host_preview.cpp']},'frames':frames,'xbox_runtime_observed':False}
    (HERE/'host_validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
