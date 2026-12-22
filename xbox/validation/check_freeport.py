"""Replay 500 views each of Freeport streets, a doorway and Halas on a PC.

Run with a converted EQOA folder and the release's original xbox/src folder.
The C++ test compares scenery depth using disc triangles. The C recorder checks
group ordering, resolved vertices and materials using identical placement traces.
All traces are generated in a temporary directory. Counts do not measure Xbox FPS.
"""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

import check_region14n as region
import check_town14n as town

q=Path(__file__).resolve().parent
DEFAULT_BASE=q.parent/'dist/source-releases/0.14.10/github-source/xbox/src'
DEFAULT_GAME=q.parent/'dist/iso-builds/0.14.10-offline/EQOA'
HALAS='13059.323f+sinf(frame*.006f)*43,56.4f,4289.59f+frame*.20f'
ROUTES={
    'Freeport street':'25305.6f+sinf(frame*.006f)*43,56.4f,15748.4f+frame*.20f',
    'Freeport doorway':'25328.4f+sinf(frame*.020f)*9,60.2f,15674.565f+cosf(frame*.015f)*8',
    'Halas':HALAS,
}

def batch(src,tmp,trace):
    # Count writes in the actual ordering helper, without Xbox instrumentation.
    header=(src/'surface_order.h').read_text()
    write='order->index[row][x]=(uint16_t)id;'
    assert write in header
    (tmp/'surface_order.h').write_text('static unsigned long long tile_writes;\n'+
                                      header.replace(write,'++tile_writes,'+write))
    return town.check(src,tmp,trace)

def run(tmp,base,game):
    src=q.parent/'src'
    region.BASE=base
    region.DATA=game
    town.data=game/'data'
    town.env=dict(town.env,C_INCLUDE_PATH=str(src))  # generated near_texture_ids.h
    town.DRIVER=town.DRIVER.replace('assert(fgetc(trace)==EOF);',
        'assert(fgetc(trace)==EOF);printf("%llu tile writes\\n",tile_writes);')
    exe=tmp/'depth.exe'
    subprocess.run([region.TOOLS/'g++.exe','-O3','-std=c++17','-fno-fast-math',
                    '-ffp-contract=off','-I',src,'-I',region.ROOT/'include',
                    q/'freeport_depth.cpp','-o',exe],env=region.ENV,check=True)
    previous,current=tmp/'previous.bin',tmp/'current.bin'
    for route,pos in ROUTES.items():
        print(route,flush=True)
        assert HALAS in region.TEST
        test=region.TEST.replace(HALAS,pos)
        before=region.run(tmp,base,test=test,trace=previous)
        after=region.run(tmp,src,test=test,trace=current)
        if pos==HALAS:
            assert before==after and previous.read_bytes()==current.read_bytes()
        else:
            subprocess.run([exe,previous,current,town.data/'w0.geo'],env=region.ENV,check=True)
        # Compare the identical old trace first to isolate the batching change.
        a=batch(base,tmp,previous)
        b=batch(src,tmp,previous)
        assert len(a)==4000 and a==b,'Changed tile output on '+route
        print('500 ordered tile digests match.',flush=True)
        if pos!=HALAS:
            print('Including updated visibility',flush=True)
            batch(src,tmp,current)

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--baseline',type=Path,default=DEFAULT_BASE)
    args.add_argument('--game',type=Path,default=DEFAULT_GAME)
    opts=args.parse_args()
    with TemporaryDirectory() as work:
        run(Path(work),opts.baseline.resolve(),opts.game.resolve())
