"""Exercise the actual bounded solid-material raster sink without a GPU."""
from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    out=HERE/'solid_renderer_host';out.mkdir(exist_ok=True)
    sources=[HERE/'solid_renderer_test.cpp',PROJECT/'native/renderer.cpp',PROJECT/'native/gs_math.cpp',PROJECT/'assets/assets.cpp',PROJECT/'native/startup_textures.cpp']
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    r=subprocess.run([str(compiler),'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-ffunction-sections','-fdata-sections','-Wall','-Wextra','-Werror','-Wl,--gc-sections',*[str(p)for p in sources],'-o',str(out/'test.exe')],env=env,capture_output=True,text=True)
    (out/'compile.log').write_text(r.stdout+r.stderr);print(r.stdout+r.stderr,end='');r.check_returncode()
    r=subprocess.run([str(out/'test.exe')],env=env,capture_output=True,text=True)
    (out/'run.log').write_text(r.stdout+r.stderr);print(r.stdout+r.stderr,end='');r.check_returncode()
    report=json.loads(r.stdout)
    report['inputs']={str(p.relative_to(PROJECT)):sha(p)for p in [*sources,PROJECT/'native/renderer.hpp',PROJECT/'native/renderer_fast.hpp',PROJECT/'native/gs_math.hpp',PROJECT/'native/startup_textures.hpp',PROJECT/'assets/assets.hpp',Path(__file__)]}
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
