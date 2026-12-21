"""Differential desktop test of the two real actors.cpp implementations."""
import argparse
from pathlib import Path
import os
import subprocess
import json
import tempfile
from reviewed import XBOX,HERE,checked_06b,sha

LAB=HERE/'runs/boot-focus'
CC=Path('C:/msys64/mingw64/bin')

def run(media,shots,save):
    env=dict(os.environ,PATH=str(CC)+os.pathsep+os.environ['PATH'])
    samples=[]
    for shot in shots:
        m=json.loads(shot.read_text())
        for p in m['samples']:
            file=XBOX.parent/p['file']
            if sha(file)!=p['sha256']:raise ValueError('Unexpected sample')
            samples.append(file)
    if not samples:raise ValueError('No scenes')
    with tempfile.TemporaryDirectory(dir=LAB) as t:
        work=Path(t)
        def build(args):
            subprocess.run(args,cwd=work,env=env,check=True,timeout=150)
        common=['-O2','-fno-fast-math','-ffp-contract=off','-I',XBOX.parent/'include','-I',XBOX/'content']
        names=['actions','player','playback','skin','set_animation']
        build([CC/'gcc.exe','-std=gnu11',*common,'-c',*[XBOX.parent/'src'/('eqoa_'+n+'.c') for n in names]])
        result=[]
        for label,source,flags in [('06b',checked_06b(),[]),('current',XBOX/'src',['-DCHECK_DELAYED'])]:
            exe=work/(label+'.exe')
            dest=work/(label+'.dat')
            build([CC/'g++.exe','-std=gnu++17',*common,*flags,'-I',source,
                   HERE/'check_deferred.cpp',*sorted(work.glob('*.o')),'-o',exe])
            trace=subprocess.check_output([exe,media,dest,*samples],env=env,timeout=180,text=True).strip()
            row=dict(label=label,trace=trace,bytes=dest.stat().st_size,sha256=sha(dest),source=sha(source/'actors.cpp'))
            print(label,trace,row['bytes'],row['sha256'],flush=True)
            result.append(row)
        if result[0]['sha256']!=result[1]['sha256']:raise ValueError('Different pose or event stream')
        if save:
            with save.open('x') as out:json.dump(dict(inputs=[sha(f) for f in samples],runs=result),out,indent=2)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,default=XBOX/'dist/playtests/Build-05/EQOA/data')
    p.add_argument('--shots',type=Path,nargs='+',default=[LAB/k/'build.json' for k in ('move113','world117')])
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    run(a.data.resolve(strict=True),a.shots,a.out)
