"""Reproduce contacts in room 206, from linked sweep to walking and placement."""
import argparse
from dataclasses import asdict
from functools import lru_cache
import json
from pathlib import Path
import random
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools import scene_compare
from tools.collision_geometry import room206, Triangle
from tools.contact import library, Comparison, F, PROBE, COLLIDE, VERTS
from tools.contact_scene import SceneSweep, compare_scene, trace_rooms
from tools.map_systems import Evidence, OUT, check
from tools.movement import shift, vec
from tools.movement_step import StepWalk, State, Input
from tools.scene_oracle import LOCATION, ANGLES

FEET = (5434.,22.6875,5295.)
TRI = Triangle((0,0,0),(4,0,0),(0,0,4),37,0,0,0)
CASES = {
    'face':(1,1,2,-2,.5), 'edge':(1,-.25,2,-2,.5), 'corner':(-.25,-.25,2,-2,.5),
    'edge overlap':(1,-.25,.1,-2,.5), 'vertex overlap':(-.25,-.25,.1,-2,.5),
    'face overlap':(1,1,.25,-2,.5), 'tangent':(1,-.5,2,-2,.5),
    'back':(1,1,-2,2,.5), 'on plane':(1,1,0,-2,.5), 'end':(1,1,2,.5,.5),
    'ray':(1,1,2,-2,0), 'ray edge':(1,0,2,-2,0), 'ray end':(1,1,2,0,0),
}


def triangle_cases(m):
    out = {}
    for label,(x,z,a,b,r) in CASES.items():
        p = m.init((x,a,z),(x,b,z),r)
        hit = m.single(p,TRI)
        out[label] = dict(changed=hit,fraction=p.fraction,kind=p.kind,normal=tuple(p.normal))
    return out


def seeded(m, count):
    rng = random.Random(0x8a7540)
    hits = 0
    def v():
        return tuple(rng.uniform(-4,4) for _ in range(3))
    for i in range(count):
        p = m.init(v(),v(),rng.choice([0,.125,.6,2.]))
        for tag in (7,-3):
            hits += m.single(p,Triangle(v(),v(),v(),tag,0,0,0))
        box = (F*6)(-1,-2,-3,1,2,3)
        m.ee.mem[VERTS:VERTS+24] = bytes(box)
        actual = m.ee.run(0x8a89c0 if p.radius else 0x8a8c48,COLLIDE,PROBE,VERTS)
        check(actual==m.lib.eqoa_probe_outside(p,box),'box culling')
    return dict(pairs=count,updates=hits)


def describe(m,hit):
    if hit:
        t = m.geo.triangles[hit.index]
        return dict(**hit._asdict(),group=t.group,strip=t.strip,within_strip=t.index)


def probes(m):
    rng = random.Random(42)
    trials = [((5434,80,5295),(5434,2,5295),r) for r in (0,.5,.6,1.2)]
    trials += [((5434,25,5295),(5434,25,5295),.6),
               ((5434,25,5295),(5450,25,5295),.6),
               ((5434,25,5295),(5300,25,5295),0),
               ((5434,25,5295),(5600,25,5295),.6),
               ((5434,25,5295),(6100,25,5295),0)]
    for _ in range(100):
        x,z = rng.uniform(5380,5490),rng.uniform(5250,5339)
        trials.append(((x,80,z),(x+rng.uniform(-40,40),2,z+rng.uniform(-40,40)),
                       rng.choice([0,.1,.6,1.,2.])))
    results = []
    for a,b,r in trials:
        raw = m.sweep(a,b,r)
        scene = compare_scene(m,a,b,r)
        full,_ = trace_rooms(m.ee.world,a,b,r,lambda *_: None)
        results.append(dict(start=vec(a),end=vec(b),radius=F(r).value,raw=describe(m,raw),
                            scene=describe(m,scene),rooms=m.ee.route.copy(),unclipped=len(full)))
    return results


def locomotion(m, actor):
    w = StepWalk()
    answers = []

    @lru_cache(None)
    def sweep(a,b,r):
        h = compare_scene(m,a,b,r)
        answers.append(dict(start=a,end=b,radius=r,hit=describe(m,h),rooms=m.ee.route.copy()))
        if h:
            return h.fraction,h.normal

    trials = []
    for x,z in ((5435,5295),(5430,5295),(5434,5285),(5434,5306),(5445,5295)):
        target = x,FEET[1],z
        move = w.compare(FEET,target,sweep,flags=1)
        trials.append(dict(start=FEET,target=target,result=asdict(move),requests=w.contacts.copy()))
    frames = []
    s = State(position=FEET,floor=FEET[1],flags=1)
    rc,initial_links = actor.move(0,FEET,scale=1.)
    check(rc==0 and initial_links,'initial unit-scale actor')
    for i in range(8):
        cmd = Input(forward=1.,run=True)
        s,landing,history = w.compare_process(s,200,sweep,cmd=cmd)
        requests = w.contacts.copy()
        calls,blend = w.compare_sprite(s,landing,1.,True)
        pos = shift(s.position,s.offset)
        rc,_ = actor.move(0,pos,op=LOCATION)
        check(rc==0,'set location')
        rc,links = actor.move(0,h=s.angles,op=ANGLES)
        check(rc==0 and links,'set angles')
        frames.append(dict(ms=200*(i+1),command=asdict(cmd),state=asdict(s),landing=landing,
                           substeps=[asdict(v) for v in history],requests=requests,
                           animation=calls,blend=blend,location=pos,links=links))
    return dict(moves=trials,frames=frames,probes=answers,scale=1.,initial_links=initial_links,
                walk_steps=w.m.steps,
                placement_steps=actor.ee.steps)


def audit():
    geo,e = room206(),Evidence()
    ee = SceneSweep(geo,e)
    with library() as lib, scene_compare.library() as scene:
        actor = scene_compare.Comparison(scene,e,ee.world)
        m = Comparison(lib,geo,ee)
        cases = triangle_cases(m)
        random_trials = seeded(m,512)
        rays = probes(m)
        walking = locomotion(m,actor)
    return dict(scope='Reconstructed scene. Only LAVASTM zone 0 room 206 sprite resident. '
                'Supplied inputs, environment and handles. No hardware trace.',
                hashes=e.hashes,cases=cases,random=random_trials,queries=rays,
                walk=walking,contact_steps=ee.steps,distinct_contact_pcs=len(ee.visited))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true',help='create missing report')
    args = parser.parse_args()
    doc = audit()
    data = (json.dumps(doc,indent=2)+'\n').encode()
    path = OUT/'contact.json'
    if args.write and not path.exists():
        path.write_bytes(data)
    check(data==path.read_bytes(),'contact evidence changed')
    print(doc['contact_steps'],'contact instructions,',len(doc['walk']['probes']),'distinct movement queries')
