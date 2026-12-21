"""Validate the staged Xbox vertex loops using live geometry and independent scalar math."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import os
import subprocess
from reviewed import checked_06d
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from span_trial import between
LAB=HERE/'runs/boot-focus'


def test(work,compiler):
    production=work==HERE.parent/'src'
    skin=False
    if not production:
        meta=json.loads((work/'build.json').read_text())
        skin=str(meta.get('refresh')).removesuffix('turn') in ('skin1','skin2','skin3')
        if work.parent!=LAB or (not skin and meta['world_trial'] not in ('span','axes','quad',)):
            raise ValueError('Select a private actor trial')
    base=checked_06d()
    env=dict(os.environ,PATH=str(compiler.parent)+';'+os.environ['PATH'])
    with TemporaryDirectory(dir=HERE,prefix='span-') as folder:
        tmp=Path(folder)
        src=(work/'video.c').read_text()
        (tmp/'span.inc').write_text(between(src,'#include "actor_spans.h"','// Start an independent model'))
        batch=src.index('static uint16_t slot[')
        draw=src.index('void draw_model(const Draw *call){')
        (tmp/'actor_draw.inc').write_text(src[batch:src.index('// Vertex approximation',batch)] +
                                           src[draw:src.index('\n}',draw)+2])
        parts=[('typedef struct Vertex ','#define MASK'),
               ('static float camera_depth(', 'typedef struct {unsigned char *base; unsigned used'),
               ('typedef float Axes ','// Defer skinning')]
        (tmp/'renderer.inc').write_text('\n'.join(between(src,k,v) for k,v in parts))
        exe=tmp/'actors.exe'
        args=['-std=gnu11','-O2','-ffp-contract=off','-fno-fast-math','-DTEST_NEAR_LAYERS',
              '-I',work,'-I',base,'-I',HERE.parents[1]/'include','-I',tmp]
        if production:args+=['-DCURRENT_CLIENT']
        if skin:args+=['-DPAIR_TRIAL','-Drefresh_method=arm']
        subprocess.run([compiler,*args,HERE/'check_actor_variants.c','-o',exe],env=env,check=True,timeout=60)
        data=HERE.parent/'dist/playtests/Build-05/EQOA/data'
        subprocess.run([exe,data/'actors.idx',data/'actors.geo'],env=env,check=True,timeout=120)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('trial')
    p.add_argument('--compiler',type=Path,default=Path('C:/msys64/mingw64/bin/gcc.exe'))
    args=p.parse_args()
    test(HERE.parent/'src' if args.trial=='current' else (LAB/args.trial).resolve(strict=True),args.compiler)
