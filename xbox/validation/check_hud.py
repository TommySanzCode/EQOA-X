"""Check production layout code against traced CLIENT calls.

The cases are synthetic. Do not infer GS pixel agreement from matching
atlas rectangles, geometry, texture coordinates or opacity.
"""
from hud_ee import HudEE,HERE
from pathlib import Path
from tempfile import TemporaryDirectory
from subprocess import run
import os,math,random,json,argparse

def trials(m):
    rng=random.Random(720)
    for i in range(768):
        level=i%60+1
        need=m.run(0x511f58,level+1)
        fifth=need//5
        xp=[0,1,need-1,need//2,need,fifth-1,fifth,fifth+1,5*fifth,5*fifth-1,
            rng.randrange(need),fifth*(2+i%3),rng.randrange(need)][i%13]
        capacity=(0,100,1023)[i%3]
        hp=i%256
        power=0 if not capacity else rng.randint(0,capacity)
        a=(i%4)*(math.pi/2) if i<4 else rng.uniform(-math.pi,math.pi)
        n=i%5+5
        row=(hp,power,capacity,level,xp,math.sin(a),rng.uniform(-.6,.6),math.cos(a),
             i%4,rng.choice([.3,.33,.475,.6,.8,.9,1.]),i%2,int(i%3!=0),i%9-1,(i//5)%n,n)
        yield row,need

def verify():
    m=HudEE()
    cases=list(trials(m))
    compiler=Path('C:/msys64/mingw64/bin/g++.exe')
    env=dict(os.environ,PATH=str(compiler.parent)+';'+os.environ['PATH'])
    with TemporaryDirectory(dir=HERE,prefix='hud-') as td:
        exe=Path(td)/'check.exe'
        run([compiler,'-std=c++17','-O2','-ffp-contract=off','-I',HERE.parent/'src','-I',
             HERE.parent/'content',HERE/'check_hud.cpp','-o',exe],env=env,check=True,timeout=45)
        lines=run([exe],input=''.join(' '.join(map(str,row))+'\n' for row,_ in cases),
                  text=True,capture_output=True,env=env,check=True,timeout=40).stdout.splitlines()
    worst=fade=0.
    plates=0
    for index,((row,need),line) in enumerate(zip(cases,lines,strict=True)):
        parts,vertices,origins,f=m.draw(*row[:11])
        assert origins==[(20,93),(20,93),(430,50),(20,348)]
        assert len(parts)==9 and len(vertices)==4
        parts+=m.extras(row[11],row[0],row[12],f,*row[13:])
        values=list(map(float,line.split()))
        assert values[1]==need
        fade=max(fade,abs(f-values[0]))
        for j,v in enumerate(vertices):
            for k,original in enumerate(v):
                error=abs(values[7+4*j+k]-original)
                if k>=2 and error>1e-8:raise AssertionError((index,j,v,values[7+4*j:11+4*j]))
                worst=max(worst,error)
        del values[7:23]
        assert len(values)==2+len(parts)*5
        for j,p in enumerate(parts):
            got=values[2+j*5:7+j*5]
            if list(p[:4])!=got[:4]:raise AssertionError((index,row,j,p,got))
            fade=max(fade,abs(p[4]-got[4]))
            plates+=1
    report=dict(cases=len(cases),ee_steps=m.steps,level_values=60,health_values=256,
                regions=4,rectangles=plates,largest_vertex_delta=worst,largest_alpha_delta=fade)
    print(report)
    assert worst<.0001 and fade<1e-7
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--report',type=Path)
    args=p.parse_args()
    result=verify()
    if args.report:args.report.write_text(json.dumps(result,indent=2)+'\n')
