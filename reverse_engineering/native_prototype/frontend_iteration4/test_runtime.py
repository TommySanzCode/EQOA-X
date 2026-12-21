"""Build and exercise the shared portable runtime; no target execution."""
import json,os,subprocess,hashlib
from pathlib import Path
from PIL import Image
import host_memory
HERE=Path(__file__).resolve().parent
def main():
    out=HERE/'host_test';out.mkdir(exist_ok=True)
    compiler=Path('C:/msys64/mingw64/bin/g++.exe')
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    files=[HERE/'runtime_test.cpp',*[HERE/'native'/f for f in ['runtime.cpp','renderer.cpp','options.cpp','ui_geometry.cpp','gs_math.cpp','options_blob.cpp','storage_io.cpp','ui_audio.cpp','ui_music.cpp','memory_error.cpp','fade.cpp','startup.cpp','eula.cpp','startup_assets.cpp','startup_textures.cpp','controller_startup.cpp']],HERE/'assets/assets.cpp',HERE.parent/'front_end_fidelity/native/title_animation.cpp']
    memory_object=host_memory.build(out,env)
    cmd=[str(compiler),'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra',*[str(f) for f in files],str(memory_object),'-o',str(out/'runtime_test.exe')]
    result=subprocess.run(cmd,capture_output=True,text=True,env=env);(out/'build.log').write_text(result.stdout+result.stderr)
    if result.returncode:print(result.stdout+result.stderr);raise SystemExit(result.returncode)
    run=subprocess.run([str(out/'runtime_test.exe')],cwd=out,capture_output=True,text=True,env=env)
    print(run.stdout+run.stderr)
    if run.returncode:raise SystemExit(run.returncode)
    verification=json.loads(run.stdout);verification['source_sha256']={str(p.relative_to(HERE)) if p.is_relative_to(HERE) else str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    (out/'verification.json').write_text(json.dumps(verification,indent=2)+'\n')
    previews=HERE/'previews';previews.mkdir(exist_ok=True)
    for p in out.glob('*.ppm'):Image.open(p).save(previews/(p.stem+'.png'))
if __name__=='__main__':main()
