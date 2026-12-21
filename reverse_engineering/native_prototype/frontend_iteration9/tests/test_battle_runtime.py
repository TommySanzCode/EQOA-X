"""Real file and menu integration, with an explicit controlled host event schedule."""
import hashlib,json,os,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent
RESEARCH=PROJECT.parent/'frontend_next_research/battle_music'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    out=HERE/'battle_runtime';out.mkdir(exist_ok=True)
    names=['runtime','renderer','options','ui_geometry','gs_math','options_blob','storage_io','ui_audio','ui_music','memory_error','fade','startup','eula','startup_assets','startup_textures','controller_startup','startup_adapter','preparation_backend','preparation_platform','startup_memory_view','startup_progress']
    sources=[HERE/'battle_runtime_test.cpp',*[PROJECT/'native'/f'{n}.cpp' for n in names],PROJECT/'assets/assets.cpp',PROJECT/'xbox/nt_file_api.cpp',PROJECT.parent/'front_end_fidelity/native/title_animation.cpp',*[RESEARCH/p for p in ('driver.cpp','stream_voice.cpp','file_reader/reader.cpp','file_reader/native_platform.cpp')]]
    network=PROJECT.parent/'frontend_next_research/network_options'
    sources += [network/p for p in('native_index/index_reader.cpp','native_index/native_platform.cpp','play_notice/notice.cpp')]
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    pins={str(p):sha(p) for p in sources+list((PROJECT/'native').glob('*.hpp'))+list(RESEARCH.glob('*.hpp'))+list((RESEARCH/'file_reader').glob('*.hpp'))+[Path(__file__)]}
    pins.update({str(p):sha(p) for folder in('native_index','play_notice') for p in(network/folder).glob('*.hpp')})
    frozen={str(p):sha(p) for folder in('native','assets','tests') for p in(PROJECT.parent/'frontend_iteration7'/folder).rglob('*') if p.is_file()and '__pycache__'not in str(p)}
    command=[str(compiler),'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',*[str(p) for p in sources],'-o',str(out/'test.exe')]
    build=subprocess.run(command,env=env,text=True,capture_output=True);(out/'build.log').write_text(build.stdout+build.stderr);assert build.returncode==0,build.stderr
    inventory=json.loads((RESEARCH/'assets/inventory.json').read_text());assert all(sha(RESEARCH/'assets'/n)==v['sha256'] for n,v in inventory['files'].items())
    run=subprocess.run([str(out/'test.exe'),str(RESEARCH/'assets')],env=env,text=True,capture_output=True,timeout=180)
    (out/'test.log').write_text(run.stdout+run.stderr);assert run.returncode==0,run.stderr
    assert all(sha(Path(p))==v for p,v in pins.items()),'Inputs changed during run'
    assert all(sha(Path(p))==v for p,v in frozen.items()),'Frozen FRT7 changed'
    report=json.loads(run.stdout);report['source_pins']=pins;report['limit']='Host integration on all eight original files, controlled worker event schedule; not measured PS2 or Xbox execution.'
    report['frt7_files_preserved']=len(frozen)
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='source_pins'},indent=2))
if __name__=='__main__':main()
