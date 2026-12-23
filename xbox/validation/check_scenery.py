"""Compile the retail scenery code against a bounded host draw recorder."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import os,subprocess,shutil
HERE=Path(__file__).resolve().parent
SRC=HERE.parent/'src'
def run(SRC,data,*defines):
    opts=['-DTEST_NEAR_LAYERS'] if (SRC/'near_texture_ids.h').is_file() else []
    if 'RUN_INDICES' in (SRC/'scenery.inc').read_text():opts.append('-DTEST_DRAW_RUNS')
    gcc=Path('C:/msys64/mingw64/bin/gcc.exe')
    env=dict(os.environ,PATH=str(gcc.parent)+';'+os.environ['PATH'])
    with TemporaryDirectory(dir=HERE,prefix='scene-') as tmp:
        exe=Path(tmp)/'verify.exe'
        src=(SRC/'video.c').read_text()
        (Path(tmp)/'span.inc').write_text(src[src.index('#include "actor_spans.h"'):src.index('// Start an independent model')])
        # Include the real group switch, fallback vertex batching and draw loop.
        # GPU reservations and unrelated sky/glow passes stay host-side stubs.
        batch=src.index('static uint16_t slot[')
        draw=src.index('void draw_model(const Draw *call){')
        (Path(tmp)/'actor_draw.inc').write_text(src[batch:src.index('// Vertex approximation',batch)] +
                                                src[draw:src.index('\n}',draw)+2])
        pieces=[('typedef struct Vertex ','#define MASK'),
                ('static float camera_depth(', 'typedef struct {unsigned char *base; unsigned used'),
                ('typedef float Axes ','// Defer skinning')]
        (Path(tmp)/'renderer.inc').write_text('\n'.join(src[src.index(a):src.index(b,src.index(a))] for a,b in pieces))
        subprocess.run([gcc,'-std=gnu11','-O2','-ffp-contract=off','-fno-fast-math',*opts,*defines,'-I',SRC,
                        '-I',HERE.parents[1]/'include','-I',tmp,HERE/'check_scenery.c','-o',exe],
                       env=env,check=True,timeout=35)
        subprocess.run([exe,data/'actors.idx',data/'actors.geo'],env=env,check=True,timeout=60)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data',type=Path,nargs='?',default=HERE.parent/'dist/EQOA/data')
    parser.add_argument('--cache-compare',action='store_true',help='Reproduce the queued-index failure in 06f and test the guard')
    options=parser.parse_args()
    define='-DCHECK_QUEUE_LIFETIME'
    if options.cache_compare:
        import sys
        sys.path.insert(0,str(HERE.parent))
        import reviewed,index_guard
        old=reviewed.checked_06f()
        run(old,options.data,define,'-DEXPECT_OLD_INDEX_BUG')
        with TemporaryDirectory(dir=HERE,prefix='guard-') as tmp:
            work=Path(tmp)/'src'
            shutil.copytree(old,work)
            index_guard.install(work,None)
            run(work,options.data,define)
    else:
        guarded='fixed_pending' in (SRC/'scenery.inc').read_text()
        run(SRC,options.data,*([define] if guarded else []))
