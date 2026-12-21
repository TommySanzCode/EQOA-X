"""Exercise FRT8's actual frontend and preparation owner with Windows files.

Renders original assets at native resolution. Movie decoding, Xbox execution,
and PS2 hardware equivalence are outside this host integration test.
"""
import hashlib,json,os,subprocess,time
from pathlib import Path
from PIL import Image
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    out=HERE/'startup_runtime_host';out.mkdir(exist_ok=True)
    before={str(p):sha(p) for folder in('native','assets','tests') for p in(PROJECT.parent/'frontend_iteration7'/folder).rglob('*') if p.is_file()and '__pycache__'not in str(p)}
    names=['runtime','renderer','options','ui_geometry','gs_math','options_blob',
           'storage_io','ui_audio','ui_music','memory_error','fade','startup','eula',
           'startup_assets','startup_textures','controller_startup','startup_adapter',
           'preparation_backend','preparation_platform','startup_memory_view','startup_progress']
    sources=[HERE/'startup_runtime_test.cpp',*[PROJECT/'native'/f'{n}.cpp' for n in names],
             PROJECT/'assets/assets.cpp',PROJECT/'xbox/nt_file_api.cpp',
             PROJECT.parent/'front_end_fidelity/native/title_animation.cpp',
             *[PROJECT.parent/'frontend_next_research/battle_music'/p for p in ('driver.cpp','stream_voice.cpp','file_reader/reader.cpp','file_reader/native_platform.cpp')]]
    network=PROJECT.parent/'frontend_next_research/network_options'
    sources += [network/p for p in('native_index/index_reader.cpp','native_index/native_platform.cpp','play_notice/notice.cpp')]
    inputs={str(p):sha(p) for p in sources+list((PROJECT/'native').glob('*.hpp'))+[Path(__file__)]}
    inputs.update({str(p):sha(p) for folder in('native_index','play_notice') for p in(network/folder).glob('*.hpp')})
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ)
    env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    command=[str(compiler),'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off',
             '-Wall','-Wextra','-Werror','-Wno-misleading-indentation',
             *[str(p) for p in sources],'-o',str(out/'test.exe')]
    result=subprocess.run(command,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (out/'compile.log').write_text(result.stdout);print(result.stdout,end='');result.check_returncode()
    fixture=out/f'f{os.getpid()}_{time.time_ns():x}'
    result=subprocess.run([str(out/'test.exe'),str(fixture),str(out)],env=env,text=True,
                          stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
    (out/'run.log').write_text(result.stdout);print(result.stdout,end='');result.check_returncode()
    report=json.loads(result.stdout.splitlines()[-1])
    assert all(sha(Path(path))==digest for path,digest in before.items())
    assert all(sha(Path(path))==digest for path,digest in inputs.items()),'Inputs changed during run'
    captures={p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.glob('*.ppm')}
    for p in out.glob('*.ppm'):
        with Image.open(p) as image:
            assert image.size==(640,448)
            image.save(p.with_suffix('.png'))
    report.update(frt7_files_preserved=len(before),fixture=str(fixture),captures=captures,inputs=inputs)
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':main()
