"""Compare mixed render against a contiguous sample oracle, including clipping and rejection."""
from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
NATIVE=HERE.parent/'native'
STREAM=HERE.parents[1]/'frontend_next_research/battle_music'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    output=HERE/'battle_mix';output.mkdir(exist_ok=True)
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    inputs=[HERE/'test_battle_mix.cpp',NATIVE/'ui_audio.cpp',NATIVE/'ui_music.cpp',STREAM/'stream_voice.cpp']
    executable=output/'test.exe'
    command=[str(compiler),'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror',*[str(p) for p in inputs],'-o',str(executable)]
    build=subprocess.run(command,env=env,text=True,capture_output=True)
    (output/'build.log').write_text(build.stdout+build.stderr);assert build.returncode==0,build.stderr
    asset=STREAM/'assets/BATTLE01.BGM';manifest=json.loads((STREAM/'assets/inventory.json').read_text());assert sha(asset)==manifest['files'][asset.name]['sha256']
    run=subprocess.run([str(executable),str(asset)],env=env,text=True,capture_output=True,timeout=60)
    (output/'test.log').write_text(run.stdout+run.stderr);assert run.returncode==0,run.stderr
    report=json.loads(run.stdout)
    report['source_pins']={str(p):sha(p) for p in inputs+[Path(__file__),NATIVE/'ui_audio.hpp',STREAM/'stream_voice.hpp',asset]}
    report['limit']='Reference-model mixed PCM ordering and transaction isolation; no PS2 waveform or native BGM execution claim.'
    (output/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='source_pins'},indent=2))
if __name__=='__main__':main()
