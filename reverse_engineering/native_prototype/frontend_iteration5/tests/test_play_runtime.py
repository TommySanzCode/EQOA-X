from pathlib import Path
import hashlib,json,os,subprocess,sys
from PIL import Image
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT));import host_memory
def main():
    out=HERE/'play_runtime_host';out.mkdir(exist_ok=True)
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    names=['runtime','renderer','options','ui_geometry','gs_math','options_blob','storage_io','ui_audio','ui_music','memory_error','fade','startup','eula','startup_assets','startup_textures','controller_startup']
    files=[HERE/'play_runtime_test.cpp',*[ROOT/'native'/f'{n}.cpp'for n in names],ROOT/'xbox/storage.cpp',ROOT/'assets/assets.cpp',ROOT.parent/'front_end_fidelity/native/title_animation.cpp']
    memory=host_memory.build(out,env)
    r=subprocess.run([str(compiler),'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra',*[str(p)for p in files],str(memory),'-o',str(out/'test.exe')],env=env,capture_output=True,text=True);(out/'build.log').write_text(r.stdout+r.stderr)
    if r.returncode:raise SystemExit(r.stderr)
    r=subprocess.run([str(out/'test.exe')],cwd=out,env=env,capture_output=True,text=True);print(r.stdout+r.stderr)
    if r.returncode:raise SystemExit(r.returncode)
    report=json.loads(r.stdout);report['inputs']={str(p.relative_to(ROOT))if p.is_relative_to(ROOT)else str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in [*files,ROOT/'native/runtime.hpp',ROOT/'native/play_gate.hpp',ROOT/'native/play_memory.hpp',ROOT/'native/play_words.hpp']}
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    for p in out.glob('*.ppm'):Image.open(p).save(p.with_suffix('.png'))
if __name__=='__main__':main()
