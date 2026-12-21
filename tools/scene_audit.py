"""Reconstruct placement on every zone and compare C with selected linked EE routines."""
import argparse
from collections import Counter
import json
from pathlib import Path
import random
import sys
if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.scene_disc import ROOT,WORLDS,load_world,check,character_box
from tools.scene_compare import library,Comparison
from tools.scene_oracle import UPDATE,PROXY,LOCATION,ANGLES,TRANSFORM,SCALE,REMOVE
from tools.map_systems import Evidence, OUT


def audit():
    evidence=Evidence()
    seen=set()
    counts=Counter()
    samples=[]
    def stats(m):
        counts['steps']+=m.ee.steps
        counts['operations']+=m.n
        seen.update(m.ee.visited)

    with library() as lib:
        for file in WORLDS:
            world=load_world(ROOT/'extracted'/file)
            for z,zone in enumerate(world.zones):
                # Only map the selected zone into this 2 MiB EE test address space.
                m=Comparison(lib,evidence,world,resident={z})
                rc,links=m.move(0,zone.center)
                check(rc==0 and links and all(i==z for i,_,_ in links),'full center placement')
                rc,simple=m.move(0,zone.center,op=PROXY)
                check(rc==0 and len(simple)==1 and simple[0][0]==z,'proxy center')
                counts['centers']+=1
                counts['links_at_centers']+=len(links)
                counts['multiple_rooms']+=int(len(links)>1)
                samples.append(dict(archive=file,zone=z,center=zone.center,
                                    full=[r for _,r,_ in links],proxy=simple[0][1]))
                stats(m)
        lava=load_world()
        m=Comparison(lib,evidence,lava,capacity=128)
        rng=random.Random(0x8878b8)
        for i in range(384):
            loc=[rng.uniform(4400,7900),rng.uniform(-80,250),rng.uniform(4050,5980)]
            if i%3==0: loc[0]=6000.
            if i%4==0: loc[2]=5000.
            h=[rng.uniform(-3.14,3.14) for _ in range(3)]
            op=TRANSFORM if i<8 else rng.choice([LOCATION,TRANSFORM,ANGLES,SCALE,UPDATE,PROXY,REMOVE])
            rc,links=m.move(i%8,loc,h,rng.choice([.125,1.,2.,5.,10.]),op)
            check(rc==0,'random placement')
            counts['stress']+=1
            counts['max_live']=max(counts['max_live'],len(links))
            counts['stress_'+hex(op)]+=1
        stats(m)
        m=Comparison(lib,evidence,lava)
        cross=[]
        for op in (TRANSFORM,PROXY):
            _,links=m.move(0,(6000,0,5000),op=op)
            cross.append(links)
        check([len(a) for a in cross]==[4,1],'cross zone case')
        stats(m)
        m=Comparison(lib,evidence,lava,capacity=1)
        failure=[]
        for p in [(5434,48,5295),(6000,50,5300),(6000,50,5300),(6000,50,5300)]:
            rc,links=m.move(0,p)
            failure.append(dict(status=rc,links=links,stamp=m.host.stamp,updates=m.host.updates))
        check([r['status'] for r in failure]==[0,-1,0,-1],'stamp retry')
        stats(m)
    return dict(scope='Supplied scene and actor pool. Header 0x6aeb9, disc world trees. Host sin/cos, allocation and initial stamps.',
                character_bounds=character_box(),counts=dict(counts,distinct_pcs=len(seen)),
                boundary=cross,allocation=failure,zones=samples)


if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--write',action='store_true')
    report=audit()
    target=OUT/'scene_placement.json'
    payload=(json.dumps(report,indent=2)+'\n').encode()
    if arg.parse_args().write and not target.exists():
        target.write_bytes(payload)
    check(target.read_bytes()==payload,'scene report changed')
    print(report['counts'])
