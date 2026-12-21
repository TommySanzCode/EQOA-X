"""Compare actual client players using the old reader and the latest candidate."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE.parent))
from actor_restart import candidate
from reviewed import checked_06e
from report_graphics import check,digest


def extract(src):
    def take(a,b):return src[src.index(a):src.index(b,src.index(a))]
    return '\n'.join([take('float distance_squared(', 'unsigned level('),
                      take('struct DiskHeader','shadow::Footprint footprints'),
                      take('Player *actor(', 'unsigned color_argb('),
                      take('extern "C" void actors_clear()', 'extern "C" void actors_trails()')])


def run(compiler,current):
    base=checked_06e()
    env=dict(os.environ,PATH=str(compiler)+';'+os.environ['PATH'])
    data=HERE.parent/'dist/playtests/Build-05/EQOA/data'
    src=(base/'actors.cpp').read_text()
    optimized=candidate(src)
    if current:
        optimized=(HERE.parent/'src/actors.cpp').read_text()
        check(extract(optimized)==extract(candidate(src)),'Unreviewed actor reader')
    with TemporaryDirectory(prefix='actor-load-',dir=HERE) as work:
        tmp=Path(work)
        def build(*args):
            subprocess.run(args,cwd=tmp,env=env,timeout=120,check=True)
        flags=['-O2','-ffp-contract=off','-fno-fast-math','-I',ROOT/'include','-I',base,'-I',tmp]
        units=['actions','set_animation','playback','player','skin']
        build(compiler/'gcc.exe','-std=c11',*flags,'-c',*[ROOT/f'src/eqoa_{k}.c' for k in units])
        results=[]
        for reuse,body in enumerate([src,optimized]):
            (tmp/'actor_reader.inc').write_text(extract(body))
            name=tmp/f'state{reuse}.bin'
            build(compiler/'g++.exe','-std=c++17',*flags,f'-DREUSE={reuse}',HERE/'check_actor_restart.cpp',
                  *[tmp/f'eqoa_{k}.o' for k in units],'-o',tmp/'check.exe')
            build(tmp/'check.exe',*[data/('actors.'+ext) for ext in ('idx','ani','frm')],name)
            results.append((name.stat().st_size,digest(name)))
        check(results[0]==results[1] and results[0][0]>0,'Different animation state')
        print('Identical animation, trigger and bone data',*results[0])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler',type=Path,default=Path('C:/msys64/mingw64/bin'))
    p.add_argument('--current',action='store_true')
    a=p.parse_args()
    run(a.compiler,a.current)
