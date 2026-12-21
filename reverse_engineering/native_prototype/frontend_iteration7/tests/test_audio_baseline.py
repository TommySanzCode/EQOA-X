"""Frozen FRT6 vs actual FRT7 no-BGM PCM and semantic-state regression."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib,json,os,subprocess,time
HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]/'frontend_iteration6/native'
NEXT=HERE.parent/'native'
STREAM=HERE.parents[1]/'frontend_next_research/battle_music'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    output=HERE/'audio_baseline';output.mkdir(exist_ok=True)
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    names=['ui_audio.cpp','ui_audio.hpp','ui_music.cpp','ui_music.hpp','ui_audio_assets.hpp','ui_audio_gaussian.hpp','ui_music_data.hpp']
    frozen={name:sha(BASE/name)for name in names}
    # Inputs containing the real original UI ADPCM and XM must be the same.
    for name in ['ui_music.cpp','ui_music.hpp','ui_audio_assets.hpp','ui_audio_gaussian.hpp','ui_music_data.hpp']:
        assert sha(BASE/name)==sha(NEXT/name),('unexpected baseline data/source difference',name)
    jobs=[('reference_audio',BASE/'ui_audio.cpp',['-Deqoa_frontend=eqoa_frt6_reference']),
          ('reference_music',BASE/'ui_music.cpp',['-Deqoa_frontend=eqoa_frt6_reference']),
          ('reference_bridge',HERE/'test_audio_baseline_backend.cpp',['-DBASELINE_FRT6']),
          ('actual_audio',NEXT/'ui_audio.cpp',[]),('actual_music',NEXT/'ui_music.cpp',[]),
          ('actual_bridge',HERE/'test_audio_baseline_backend.cpp',[]),
          ('actual_stream',STREAM/'stream_voice.cpp',[]),('test',HERE/'test_audio_baseline.cpp',[])]
    flags=['-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-Wno-misleading-indentation']
    def build(job):
        name,path,extra=job;obj=output/(name+'.o')
        command=[str(compiler),*flags,*extra,'-c',str(path),'-o',str(obj)]
        run=subprocess.run(command,env=env,text=True,capture_output=True)
        (output/(name+'.build.log')).write_text(run.stdout+run.stderr)
        return obj,run.returncode,run.stderr
    with ThreadPoolExecutor(max_workers=3)as pool:compiled=list(pool.map(build,jobs))
    errors=[text for _,code,text in compiled if code];assert not errors,'\n'.join(errors)
    exe=output/'test.exe';link=subprocess.run([str(compiler),*[str(p)for p,_,_ in compiled],'-o',str(exe)],env=env,text=True,capture_output=True)
    (output/'link.log').write_text(link.stdout+link.stderr);assert link.returncode==0,link.stderr
    start=time.monotonic();run=subprocess.run([str(exe)],env=env,text=True,capture_output=True,timeout=180)
    (output/'test.log').write_text(run.stdout+run.stderr);assert run.returncode==0,run.stderr
    assert {name:sha(BASE/name)for name in names}==frozen,'Frozen FRT6 input changed during test'
    report=json.loads(run.stdout);report['elapsed_seconds']=round(time.monotonic()-start,3)
    source_paths=[BASE/n for n in names]+[NEXT/n for n in names]+[HERE/n for n in('test_audio_baseline.cpp','test_audio_baseline.hpp','test_audio_baseline_backend.cpp','test_audio_baseline.py')]+[STREAM/n for n in('stream_voice.cpp','stream_voice.hpp','stream_ring.hpp')]
    report['source_pins']={str(p):sha(p)for p in source_paths}
    report['object_pins']={p.name:sha(p)for p,_,_ in compiled};report['executable_sha256']=sha(exe)
    report['compiler']=subprocess.run([str(compiler),'--version'],env=env,text=True,capture_output=True,check=True).stdout.splitlines()[0]
    report['limits']=['Frozen FRT6 native reference compiled unchanged into separate translation units with an isolated namespace; not original PS2 PCM evidence.',
        'No stream service is attached. Both null Player and an inactive value-owned Player are tested; active BGM is outside this regression.',
        'Meaningful queue/voice/tracker/allocation/sample-clock fields are serialized individually; struct padding, pointers and added transport storage are never compared bytewise.',
        'FRT6 files remained byte-identical before and after the test; no Xbox build or emulator run.']
    (output/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items()if k not in('source_pins','object_pins','limits')},indent=2))
if __name__=='__main__':main()
