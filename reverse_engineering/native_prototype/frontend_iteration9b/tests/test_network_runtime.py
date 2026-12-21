"""FRT8 real-file startup/Play integration with the original renderer and inputs."""
import hashlib,json,os,subprocess,time
from pathlib import Path
from PIL import Image
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    out=HERE/'network_runtime_host';out.mkdir(exist_ok=True)
    names=['runtime','renderer','options','ui_geometry','gs_math','options_blob','storage_io','ui_audio','ui_music','memory_error','fade','startup','eula','startup_assets','startup_textures','controller_startup','startup_adapter','preparation_backend','preparation_platform','startup_memory_view','startup_progress']
    battle=PROJECT.parent/'frontend_next_research/battle_music'
    network=PROJECT.parent/'frontend_next_research/network_options'
    sources=[HERE/'network_runtime_test.cpp',*[PROJECT/'native'/f'{n}.cpp' for n in names],PROJECT/'assets/assets.cpp',PROJECT/'xbox/nt_file_api.cpp',PROJECT.parent/'front_end_fidelity/native/title_animation.cpp',*[battle/p for p in ('driver.cpp','stream_voice.cpp','file_reader/reader.cpp','file_reader/native_platform.cpp')],*[network/p for p in('native_index/index_reader.cpp','native_index/native_platform.cpp','play_notice/notice.cpp')]]
    headers=[p for folder in(PROJECT/'native',PROJECT/'assets',PROJECT/'xbox',battle,battle/'file_reader',network/'native_index',network/'play_notice') for p in folder.glob('*.hpp')]
    measurement=network/'play_notice/tests/english_measure.json'
    assert json.loads(measurement.read_text())['window_rows']==5
    pins={str(p):sha(p) for p in sources+headers+[Path(__file__),measurement]}
    frozen={str(p):sha(p) for folder in('native','assets','tests') for p in(PROJECT.parent/'frontend_iteration7'/folder).rglob('*') if p.is_file()and '__pycache__'not in str(p)}
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    command=[str(compiler),'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',*[str(p) for p in sources],'-o',str(out/'test.exe')]
    build=subprocess.run(command,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (out/'compile.log').write_text(build.stdout);print(build.stdout,end='');build.check_returncode()
    fixture=out/f'f{os.getpid()}_{time.time_ns():x}'
    run=subprocess.run([str(out/'test.exe'),str(fixture),str(out)],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
    (out/'run.log').write_text(run.stdout);print(run.stdout,end='');run.check_returncode()
    assert all(sha(Path(p))==v for p,v in pins.items()),'Inputs changed during run'
    assert all(sha(Path(p))==v for p,v in frozen.items()),'Frozen FRT7 changed'
    report=json.loads(run.stdout.splitlines()[-1]);report.update(fixture=str(fixture),source_pins=pins,frt7_files_preserved=len(frozen))
    report['captures']={p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.glob('*.ppm')}
    for p in out.glob('*.ppm'):
        with Image.open(p) as image:
            assert image.size==(640,448);image.save(p.with_suffix('.png'))
    report['limit']='Actual host frontend and Windows files; source-derived control expectations. No Xbox execution, PS2 framebuffer comparison, network configuration chooser or login service.'
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
