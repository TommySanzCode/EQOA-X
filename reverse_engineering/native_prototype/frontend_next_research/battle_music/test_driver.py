"""Run actual files through the BGM driver and value-owned voice model."""
import hashlib,json,os,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent;BASE=HERE.parents[1]/'frontend_iteration6/native'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    manifest=HERE/'assets/inventory.json';assets=json.loads(manifest.read_text())
    asset_pins={str(HERE/'assets'/n):r['sha256'] for n,r in assets['files'].items()}
    for path,digest in asset_pins.items():assert sha(Path(path))==digest
    folder=HERE/'tests/driver';folder.mkdir(parents=True,exist_ok=True)
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');exe=folder/'test.exe'
    units=[HERE/'test_driver.cpp',HERE/'driver.cpp',HERE/'stream_voice.cpp',HERE/'file_reader/reader.cpp',HERE/'file_reader/native_platform.cpp',BASE/'ui_audio.cpp',BASE/'ui_music.cpp']
    command=[str(compiler),'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror',*[str(p) for p in units],'-o',str(exe)]
    env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    build=subprocess.run(command,capture_output=True,text=True,env=env)
    (folder/'build.log').write_text(build.stdout+build.stderr);assert build.returncode==0,build.stderr
    result=subprocess.run([str(exe),str((HERE/'assets').resolve())],capture_output=True,text=True,env=env,timeout=120)
    (folder/'test.log').write_text(result.stdout+result.stderr);assert result.returncode==0,result.stderr
    for path,digest in asset_pins.items():assert sha(Path(path))==digest
    report=json.loads(result.stdout)
    paths=units+[HERE/'driver.hpp',HERE/'stream_voice.hpp',HERE/'stream_ring.hpp',HERE/'file_reader/reader.hpp',Path(__file__),manifest,BASE/'ui_audio.hpp',BASE/'ui_audio_assets.hpp',BASE/'ui_audio_gaussian.hpp',BASE/'ui_music.hpp']
    report['source_pins']={str(p):sha(p) for p in paths};report['asset_pins']=asset_pins
    report['limits']=['Actual Windows file/thread lifecycle plus reference PCM model. No Xbox runtime integration or PS2 audio parity.',
        'Test supplies discrete worker events every800 generated samples; this is an explicit test schedule, not verified original vblank timing.',
        'Source EOF cutoff follows actual NAX half crossing and does not drain the last queued chunk. Native phase and I/O retry semantics still need integration.']
    (folder/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in('source_pins','asset_pins')},indent=2))
if __name__=='__main__':main()
