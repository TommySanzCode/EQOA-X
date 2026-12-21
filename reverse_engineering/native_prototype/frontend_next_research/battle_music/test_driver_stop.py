"""Compare native owned-reader stop continuations with original IOP traces."""
from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]/'frontend_iteration6/native'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def original(events,descriptor):
    result=[]
    for e in events:
        kind=e[0]
        if kind=='stop_request':result.append('request')
        elif kind=='read':result.append('read'+str(e[1]))
        elif kind=='dma_submit':
            source=e[1]-0x300000;result.append('transfer'+str(source//0x20000)+('R'if source%0x20000 else'L'))
        elif kind=='dma_status':
            assert e[1]==1,'Only actual synchronous-copy completion1 is the native adapter domain'
            result.append('poll')
        elif kind=='wait_vblank_end':result.append('wait_main'if e[1]=='main'else'wait_'+e[1])
        elif kind=='worker_ack':result.append('ack')
        elif kind=='switch':assert e[1:]==[0x1601,0xc00000];result.append('koff')
        elif kind=='close':result.append('close')
        elif kind not in('attr','nax'):raise AssertionError(e)
    # The original fixture records entry to an already-running DMA wait before
    # injecting stop INSIDE that call. Native trace records the supplied wait's
    # return. Normalize that single marker to its return after request.
    at=result.index('request')
    if at and result[at-1].startswith('wait_dma'):
        result[at-1:at+1]=['request',result[at-1]]
    result=result[result.index('request'):]
    # Original0x408's separately proven completion after worker acknowledgment:
    # unconditional KOFF, then close only when descriptor remains nonnegative.
    result+=['koff']+(['close']if descriptor!=0xffffffff else[])
    return result
def main():
    evidence=HERE/'host/stop_handshake_verification.json';source=json.loads(evidence.read_text())
    assert source['status']=='passed'and source['mismatches']==0
    traces={r['case']:r for r in source['traces']}
    out=HERE/'tests/driver_stop';out.mkdir(parents=True,exist_ok=True)
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    units=[HERE/n for n in ['test_driver_stop.cpp','driver.cpp','stream_voice.cpp','file_reader/reader.cpp','file_reader/native_platform.cpp']]+[BASE/'ui_audio.cpp',BASE/'ui_music.cpp']
    # The host fixture deliberately keeps several value-owned 256KiB objects
    # in one optimized test frame. Production owners allocate those separately.
    command=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wl,--stack,16777216',*[str(p)for p in units],'-o',str(out/'test.exe')]
    build=subprocess.run(command,env=env,text=True,capture_output=True);(out/'build.log').write_text(build.stdout+build.stderr);assert build.returncode==0,build.stderr
    inventory=HERE/'assets/inventory.json';pins={n:r['sha256']for n,r in json.loads(inventory.read_text())['files'].items()}
    assert all(sha(HERE/'assets'/n)==v for n,v in pins.items())
    run=subprocess.run([str(out/'test.exe'),str(HERE/'assets')],env=env,text=True,capture_output=True,timeout=60)
    (out/'test.log').write_text(run.stdout+run.stderr);assert run.returncode==0,(run.returncode,run.stderr)
    report=json.loads(run.stdout)
    for row in report['traces']:
        events=row['events'];events=events[events.index('request'):]
        expected=original(traces[row['case']]['events'],traces[row['case']]['descriptor'])
        assert events==expected,(row['case'],events,expected)
        row['expected']=expected
    assert all(sha(HERE/'assets'/n)==v for n,v in pins.items())
    report.update(status='passed',comparative_cases=len(report['traces']),differences=0,original_assets_preserved=True,
        inputs={str(p):sha(p)for p in units+[HERE/'driver.hpp',HERE/'stream_voice.hpp',HERE/'stream_ring.hpp',HERE/'file_reader/reader.hpp',BASE/'ui_audio.hpp',BASE/'ui_audio_gaussian.hpp',BASE/'ui_audio_assets.hpp',BASE/'ui_music.hpp',Path(__file__),evidence,inventory]},
        limits=['Actual Windows file/thread ownership; controlled stop/wait/error scheduling.',
                'Native copies complete synchronously; original DMA-not-ready variants are outside this adapter domain.',
                'Original IRQ-disable call is an external hardware boundary omitted from the voice-only event comparison.',
                'No runtime integration, native cadence measurement, or PS2 audio parity claim.'])
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ['status','checks','comparative_cases','differences','original_assets_preserved']}))
if __name__=='__main__':main()
