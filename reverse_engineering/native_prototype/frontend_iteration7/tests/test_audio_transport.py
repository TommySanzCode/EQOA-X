"""Actual FRT7 Mixer transport versus pinned original queue and combined Process."""
from pathlib import Path
import hashlib,json,os,struct,subprocess,sys
HERE=Path(__file__).resolve().parent
NATIVE=HERE.parent/'native'
STREAM=HERE.parents[1]/'frontend_next_research/battle_music'
sys.path.insert(0,str(STREAM/'transport'))
from test_transport import EE,programs,initial,commands,DEVICE,REPLY,SCRATCH,USED,bits
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def normalize(batch):
    return [(c,(struct.pack('<8I',*a[:8]).split(b'\0')[0].decode(),a[8])if c==13 else list(a))for c,a in batch]
def compare(report):
    program=programs()['EE'];cases=steps=0
    for run in report['admissions']:
        m=EE(program);initial(m,[])
        for command,value,actual in run:
            args=list(struct.unpack('<8I',b'bgm\\battle01.bgm\0'.ljust(32,b'\0')))+[0x30000]if command==13 else[value]
            for i,v in enumerate(args):m.store(SCRATCH+4*i,4,v)
            before=m.load(USED,4);m.invoke(0x8b9490,command,len(args))
            assert int(m.load(USED,4)>before)==actual,(command,before,actual)
            cases+=1
        steps+=m.steps
    for case in report['frames']:
        m=EE(program);initial(m,case['prior'])
        schedule=case['schedule'];m.check_schedule=[(int(schedule!=0),False),(int(schedule==1),schedule==2)]
        for off,value in[(0xd6c,'bgm\\battle01.bgm'),(0xe6c,''),(0xf6c,''),(0x106c,'')]:m.text(DEVICE+off,value)
        for off,value in[(0x116c,0),(0x1170,0),(0x1174,bits(.5)),(0xd64,bits(.75)),(0x1178,0x30000)]:m.store(DEVICE+off,4,value)
        m.store(REPLY+24,4,0);m.watching=True;m.invoke(0x8b6d48,DEVICE)
        original=[(r['mode'],normalize(r['commands']))for r in m.send_calls]
        native=[(r['mode'],normalize(r['commands']))for r in case['batches']]
        assert native==original,(case['used'],schedule,native,original)
        assert normalize(case['remaining'])==normalize(commands(m)),(case['used'],schedule,'remaining')
        assert case['fade']==1 and m.load(DEVICE+0x1170,4)==bits(1)
        cases+=1;steps+=m.steps
    return cases,steps
def main():
    output=HERE/'audio_transport';output.mkdir(exist_ok=True)
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    inputs=[HERE/'test_audio_transport.cpp',NATIVE/'ui_audio.cpp',NATIVE/'ui_music.cpp',STREAM/'stream_voice.cpp']
    exe=output/'test.exe'
    args=[str(compiler),'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',*[str(p)for p in inputs],'-o',str(exe)]
    build=subprocess.run(args,env=env,text=True,capture_output=True);(output/'build.log').write_text(build.stdout+build.stderr)
    assert build.returncode==0,build.stderr
    run=subprocess.run([str(exe)],env=env,text=True,capture_output=True,timeout=60);(output/'test.log').write_text(run.stdout+run.stderr)
    assert run.returncode==0,run.stderr
    actual=json.loads(run.stdout);cases,steps=compare(actual)
    dependencies=[NATIVE/n for n in('ui_audio.hpp','ui_music.hpp','ui_audio_assets.hpp','ui_audio_gaussian.hpp','ui_music_data.hpp')]
    dependencies += [STREAM/n for n in('controller.hpp','stream_voice.hpp','stream_ring.hpp','transport/test_transport.py','transport/source/evidence.json')]
    dependencies += [HERE.parents[1]/'frontend_iteration6/native/ui_audio_gaussian.hpp']
    report=dict(status='passed',native_checks=actual['native_checks'],source_comparison_cases=cases,original_instructions=steps,mismatches=0,
        combined_source_frames=len(actual['frames']),queue_admissions=sum(map(len,actual['admissions'])),
        source_pins={str(p):sha(p)for p in inputs+[Path(__file__)]+dependencies},
        limits=['Controlled BGM services exercise actual native Mixer; no real file worker or emulator execution.',
                'Native failure latch is an explicit boundary, not original SIF error equivalence.',
                'Source Process comparison covers resident assets and explicit completion schedules; PCM/IRQ phase remains separate.',
                'Private state is observed for submitted batch traces and cleanup phase; production queue, send, service and render methods execute unchanged.'])
    (output/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items()if k not in('source_pins','limits')},indent=2))
if __name__=='__main__':main()
