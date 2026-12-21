"""Replay the five direct room 206 Moves, then pause streaming for the dry walk."""
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.combined_scene import Scene, SCENE, WALK
from tools.contact import Vec
from tools.map_systems import OUT, check
from tools.movement_step import State, Input
from tools.native_capsule import library
from tools.process_native import Controller
from tools.scene_physics import MOVE
from tools.scene_physics_audit import save
from tools.walk_native import Point


def direct(s,row):
    p = s.p
    start,target = row['start'],row['target']
    state = State(position=start,floor=start[1],flags=1)
    p.setup(state)
    p.store(WALK+0x64,-1)
    s.limits.clear()
    struct.pack_into('<3f',p.mem,WALK+0xb0,*target)
    check(p.run(MOVE,WALK,0,SCENE,step_limit=6000000)==0,'linked Move')
    c = Controller.start(state)
    check(s.lib.eqoa_walk_move(c.walk,Point(Vec(*target)),0,s.world.service,s.world.context),
          'C Move')
    calls = [q for q in p.calls if q[0]=='solid']
    s.compare()
    check(c.state()==p.state(),'direct Move state')
    check(p.fit_points==(tuple(c.walk.lower),tuple(c.walk.upper)),'fit bounds')
    for field,_ in c.walk._fields_:
        v = getattr(c.walk,field)
        check((list(v) if isinstance(v,Vec) else v)==row['result'][field],field)
    check(len(s.limits)==len(calls),'probe count')
    probes = []
    for q,(pc,limit) in zip(calls,s.limits):
        probes.append(dict(pc=f'{pc:08x}',start=q[1],end=q[2],limit=limit,
                           fraction=q[5][0] if q[5] else None))
    return dict(target=target,position=p.state().position,probes=probes)


def audit():
    source = (OUT/'contact.json').read_bytes()
    walk = json.loads(source)['walk']
    with library() as lib:
        s = Scene(lib)
        polls = []
        for ready in (True,False,False,True,True):
            events = s.tick(5471.5,ready)
            polls.append(dict(ready=ready,events=[row[0] for row in events],
                              terrain=s.resident.get(206),proxies=len(s.active)))
        check(len(s.active)==14 and not s.bound,'expected dormant proxies')
        moves = [direct(s,row) for row in walk['moves']]
        start = walk['moves'][0]['start']
        s.place('runner',start)
        s.start('runner',State(position=start,floor=start[1],flags=1))
        frames = []
        previous = 0
        for row in walk['frames']:
            # Introduce a 200 ms stall only before the second movement frame.
            elapsed = row['ms']-previous+(200 if len(frames)==1 else 0)
            previous = row['ms']
            state,landing,calls = s.frame(elapsed,Input(**row['command']))
            check(state==State(**row['state']).rounded() and landing==row['landing'],'frame')
            check(json.loads(json.dumps(list(map(asdict,s.p.substeps))))==row['substeps'],
                  'original 56-step route')
            frames.append(dict(elapsed=elapsed,skipped=list(s.skipped),steps=len(s.p.substeps),
                               queries=len(calls),position=state.position))
        for _ in range(9):
            s.tick(5471.5)
        check(len(s.bound)==14,'resumed replacement')
        s.drain()
        s.release('runner')
        s.finish()
        return dict(contact_sha256=sha256(source).hexdigest(),polls=polls,moves=moves,
                    frames=frames,counts=s.counts,scene=s.ee.steps,physics=s.p.steps)


if __name__=='__main__':
    result = audit()
    save('retry_audit',result)
    print(result['counts'])
