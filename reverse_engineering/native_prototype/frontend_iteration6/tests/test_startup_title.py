"""Compare title controller and callback order with pinned SETUP instructions."""
import hashlib,itertools,json,os,random,struct,subprocess
from pathlib import Path
from test_timer_contract import Machine,MASK,signed
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent
SOURCE=PROJECT/'title_source'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class TitleMachine(Machine):
    def __init__(self,base,raw):super().__init__(base,raw);self.f=[0]*32
    def plain(self,w):
        op,rs,rt=w>>26,(w>>21)&31,(w>>16)&31;imm=signed(w&65535,16)
        if op==0x0a:self.steps+=1;self.r[rt]=int(signed(self.r[rs],64)<imm)
        elif op==0x31:self.steps+=1;self.f[rt]=self.load((self.r[rs]+imm)&MASK,4)
        else:super().plain(w)
def original(program,operation,counter,ready,pending,status,copy_result):
    if operation==0:m=TitleMachine(0x414a24,program[0x414a24])
    elif operation==1:m=TitleMachine(0x415148,program[0x415140][8:])
    else:m=TitleMachine(0x415140,program[0x415140][:8])
    m.r[18]=0x50000;m.r[19]=m.r[29]+0x30;m.r[20]=0x70000
    m.r[16]=0x50000;m.r[4]=0x50000;m.r[5]=status&MASK
    m.store(0x52640,4,counter);m.store(0x52644,4,pending);m.store(0x52650,4,ready)
    m.store(0x52654,4,0) # completion is explicitly startup, not active-Play
    m.store(0x7004c,4,0x71000);m.store(0x60008,4,0x3f200000);m.store(0x6000c,4,0x3e800000)
    events=[]
    def api(target):
        if target==0x8c7c70:
            assert m.r[4]==0x50000;events.append([0,m.r[5],0,0])
        elif target==0xa03020:
            assert m.r[4]==0x50000;events.append([1,m.r[6],m.load(m.r[5],4),m.load(m.r[5]+4,4)])
        elif target==0x8035c8:
            assert m.r[4]==0;events.append([2,0,0,0]);m.r[2]=status&MASK;return
        elif target==0x803738:
            events.append([3,m.load(0x52640,4),m.load(0x52650,4),0]);m.r[2]=copy_result&MASK;return
        elif target==0x8bed80:m.r[2]=0x60000;return
        elif target in(0x479ff0,0x131470):pass # formatting/logging return is not used for control
        elif target==0x8b8280:
            assert m.r[4]==0x71000 and m.r[5]in(0,1)
            assert m.f[12]==[0x3f200000,0x3e800000][m.r[5]]
            events.append([4,m.r[5],0,0])
        elif target==0x8c7e18:
            assert(m.r[4],m.r[5],m.r[6])==(0x50000,0x50000,1);events.append([5,0,0,0])
        else:raise AssertionError(hex(target))
        m.r[2]=0
    m.api=api;m.run()
    return [m.load(0x52640,4),m.load(0x52650,4),m.load(0x52644,4),len(events)]+sum(events,[]),m.steps
def main():
    evidence=json.loads((SOURCE/'source_evidence.json').read_text());program={}
    for r in evidence['slices']:
        a=int(r['address'],16);p=SOURCE/f'{a:08x}.analysis_mips.bin';o=SOURCE/f'{a:08x}.original_mips.bin'
        assert sha(p)==r['analysis_sha256']and sha(o)==r['original_sha256'];program[a]=p.read_bytes()
    preserved={str(p):sha(p)for p in(PROJECT.parent/'frontend_iteration5/native').glob('*')if p.is_file()}
    out=HERE/'startup_title_host';out.mkdir(exist_ok=True)
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    subprocess.run([str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(HERE/'startup_title_bridge.cpp'),'-o',str(out/'bridge.exe')],env=env,check=True)
    subprocess.run([str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(HERE/'startup_title_test.cpp'),'-o',str(out/'test.exe')],env=env,check=True)
    test=subprocess.run([str(out/'test.exe')],env=env,text=True,stdout=subprocess.PIPE,check=True);unit=json.loads(test.stdout)
    commands=[];expected=[];steps=0;counts={0:0,1:0,2:0}
    rng=random.Random(0x414a24)
    counters=list(range(36))+[0x7fffffff,0x80000000,0xfffffffd,0xfffffffe,0xffffffff]
    cases=list(itertools.product(counters,(0,1,7),(0,0x7777),(-1,0,1,3,0x100000000),(-1,0,1)))
    for op in range(3):
        for c in cases:
            if op==1:c=(*c[:3],rng.choice([-2,0,1,0x1234]),c[4])
            if op==2:c=(*c[:3],rng.choice([0,1,0x1234,0xffffffff]),c[4])
            actual,n=original(program,op,*c);steps+=n;counts[op]+=1
            commands.append(' '.join(map(str,(op,*c))));expected.append(' '.join(map(str,actual)))
    run=subprocess.run([str(out/'bridge.exe')],input='\n'.join(commands)+'\n',env=env,text=True,stdout=subprocess.PIPE,check=True)
    output=run.stdout.splitlines();assert len(output)==len(expected)
    for a,b,c in zip(output,expected,commands):assert a==b,(c,a,b)
    assert all(sha(Path(p))==v for p,v in preserved.items())
    report=dict(source_words=evidence['words_checked'],draw_cases=counts[0],completion_cases=counts[1],child_close_cases=counts[2],
        boundary_and_sequence_checks=unit['checks'],interpreted_instructions=steps,mismatches=0,
        frt5_native_files_preserved=len(preserved),inputs={str(p.relative_to(PROJECT)):sha(p)for p in(PROJECT/'native/startup_title.hpp',HERE/'startup_title_bridge.cpp',HERE/'startup_title_test.cpp',SOURCE/'source_evidence.json')},
        scope='Title startup counter, close/refocus ordering, readiness, copy result ignored, loaded volume class order. Original code interpreted with mocked APIs; no UI/window lifecycle, audio mixing or target execution.')
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
