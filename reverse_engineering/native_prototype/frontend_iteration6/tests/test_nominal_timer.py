"""Check nominal native QPC conversion against arbitrary-precision arithmetic."""
import hashlib,json,os,random,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent
MAX=(1<<64)-1
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    out=HERE/'nominal_timer_host';out.mkdir(exist_ok=True)
    preserved={str(p):sha(p)for p in(PROJECT.parent/'frontend_iteration5/native').glob('*')if p.is_file()}
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    sources=[HERE/'nominal_timer_test.cpp',PROJECT/'native/nominal_timer.cpp']
    exe=out/'test.exe';subprocess.run([str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror',*[str(p)for p in sources],'-o',str(exe)],env=env,check=True)
    r=subprocess.run([str(exe)],text=True,stdout=subprocess.PIPE,env=env,check=True);report=json.loads(r.stdout)
    rng=random.Random(12288);frequencies=[0,1,25,400,491,492,1000,1000000,10000000,733333333,MAX//25,MAX//25+1,MAX]
    elapsed=[0,1,2,18749,18750,18751,(1<<32)-1,1<<32,(1<<63)-1,1<<63,MAX]
    cases=[(e,f)for e in elapsed for f in frequencies]
    for frequency in frequencies[1:-2]:
        for periods in(1,2,50,491,492,12288,1<<32,1<<60):
            boundary=(periods*frequency*25+12287)//12288
            for e in(boundary-1,boundary,boundary+1):
                if 0<=e<=MAX:cases.append((e,frequency))
    cases += [(rng.getrandbits(64),rng.choice(frequencies+[rng.getrandbits(64)]))for _ in range(40000)]
    commands=''.join(f'{e} {f}\n'for e,f in cases)
    r=subprocess.run([str(exe),'convert'],input=commands,text=True,stdout=subprocess.PIPE,env=env,check=True)
    lines=r.stdout.splitlines();assert len(lines)==len(cases)
    successes=wrapped=failures=0
    for (e,f),line in zip(cases,lines):
        q=e*12288//(f*25)if f else 0;ok=bool(f and f<=MAX//25 and q<=MAX)
        expected=(1,(2*q)&MAX)if ok else(0,123)
        assert tuple(map(int,line.split()))==expected,(e,f,line,expected)
        successes+=ok;failures+=not ok;wrapped+=ok and q>MAX//2
    assert all(sha(Path(p))==v for p,v in preserved.items())
    report.update(arithmetic_cases=len(cases),successful_conversions=successes,source_domain_wrap_cases=wrapped,
        rejected_range_cases=failures,mismatches=0,frt5_native_files_preserved=len(preserved),
        inputs={str(p.relative_to(PROJECT)):sha(p)for p in sources+[PROJECT/'native/nominal_timer.hpp']},
        scope='Native nominal QPC epoch using exact 12288/(25*QPF) event rate. Unknown original IRQ phase/delivery remain documented platform differences; media clocks unchanged.')
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
