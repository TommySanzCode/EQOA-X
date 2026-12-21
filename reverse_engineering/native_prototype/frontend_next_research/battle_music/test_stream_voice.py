"""Compare BGM voice model with unchanged tested FRT6 PCM kernel on original assets."""
import hashlib,json,os,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]/'frontend_iteration6/native'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    manifest=HERE/'assets/inventory.json';assets=json.loads(manifest.read_text())
    for name,row in assets['files'].items():assert sha(HERE/'assets'/name)==row['sha256']
    folder=HERE/'tests/stream_voice';folder.mkdir(parents=True,exist_ok=True)
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');exe=folder/'test.exe'
    inputs=[HERE/'test_stream_voice.cpp',HERE/'stream_voice.cpp',BASE/'ui_audio.cpp',BASE/'ui_music.cpp']
    command=[str(compiler),'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror',*[str(p) for p in inputs],'-o',str(exe)]
    env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    build=subprocess.run(command,capture_output=True,text=True,env=env)
    (folder/'build.log').write_text(build.stdout+build.stderr);assert build.returncode==0,build.stderr
    run=subprocess.run([str(exe),str(HERE/'assets')],capture_output=True,text=True,env=env,timeout=60)
    (folder/'test.log').write_text(run.stdout+run.stderr);assert run.returncode==0,run.stderr
    report=json.loads(run.stdout)
    pins=inputs+[HERE/'stream_voice.hpp',HERE/'stream_ring.hpp',Path(__file__),BASE/'ui_audio.hpp',BASE/'ui_audio_gaussian.hpp',BASE/'ui_audio_assets.hpp',BASE/'ui_music.hpp',manifest]
    report['source_pins']={str(p):sha(p) for p in pins}
    report['limit']='Reference-model sample/envelope/position parity using original disc bytes; not PS2 waveform evidence. File/DMA timing, driver EOF/stop, and runtime integration are separate work.'
    (folder/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='source_pins'},indent=2))
if __name__=='__main__':main()
