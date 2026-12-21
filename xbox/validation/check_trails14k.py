"""Replay a Halas starter weapon through the production actor and ribbon code."""
import os, subprocess, tempfile
from pathlib import Path

q=Path(__file__).resolve().parent
x=q.parent
src=x/'src'
data=x/'dist/playtests/Build-05/EQOA/data'
tools=Path('C:/msys64/mingw64/bin')
env=dict(os.environ,PATH=str(tools)+os.pathsep+os.environ['PATH'])
with tempfile.TemporaryDirectory() as work:
    tmp=Path(work)
    def run(*cmd):
        subprocess.run(cmd,cwd=tmp,env=env,check=True)
    actor=(src/'actors.cpp').read_text()
    harness=(q/'check_actor_restart.cpp').read_text()
    # Keep the actor metadata reader and mock only file service, sound and GPU.
    def piece(a,b):
        return actor[actor.index(a):actor.index(b,actor.index(a))]
    code=harness[:harness.index('namespace sweep')]+piece('float distance_squared','unsigned level(')+piece('struct DiskHeader','shadow::Footprint footprints')
    code+=piece('Player *actor(', 'unsigned color_argb(')+harness[harness.index('static Bytes file('):harness.index('int main(')]
    (tmp/'reader.inc').write_text(code)
    flags=['-O2','-fno-fast-math','-ffp-contract=off','-I',x.parent/'include','-I',src,'-I',x/'content','-I',tmp]
    units=['actions','set_animation','player','playback','skin']
    run(tools/'gcc.exe','-std=gnu11',*flags,'-c',*[x.parent/f'src/eqoa_{u}.c' for u in units])
    run(tools/'g++.exe','-std=gnu++17',*flags,q/'check_trails14k.cpp',*sorted(tmp.glob('*.o')),'-o',tmp/'test.exe')
    run(tmp/'test.exe',*[data/('actors.'+ext) for ext in ('idx','ani','frm')])
