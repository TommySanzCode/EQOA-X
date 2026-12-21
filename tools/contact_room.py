"""Load the collision dependencies of every placement owned by room 206."""
from dataclasses import asdict
from functools import lru_cache
import json
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools import contact, scene_compare
from tools.contact_actor import StaticScene
from tools.map_systems import OUT, check
from tools.movement_step import StepWalk, State, Input

DISPATCH = {'simple':(0x88e150,0x88e170),'group':(0x85f8d0,0x85fb20),
            'LOD':(0x86eea8,0x86ef20),'particle':(0x8718e0,0x8718e8),
            'stream':(0x89b570,0x89b578)}


def audit():
    reference = json.loads((OUT/'contact.json').read_bytes())['walk']
    with contact.library() as lib, scene_compare.library() as sl:
        m = StaticScene(lib,sl,complete=True)
        casts = []
        for obj in m.actors:
            x,y,z = obj.placement[:3]
            a,b = (x,y+6,z),(x,y-2,z)
            for radius in (0.,.6):
                winner,hit = m.compare(a,b,radius)
                check(winner==(obj.ordinal if obj.mesh else None),'unexpected vertical contact')
                casts.append(dict(ordinal=obj.ordinal,key=f'{obj.key:08x}',start=a,end=b,
                                  radius=radius,winner=winner,hit=hit._asdict() if hit else None))
        x,y,z = m.actors[1].placement[:3]
        a,b = (x-1.2,y+1,z),(x-1.2,y-1,z)
        for r in (0.,.1):
            check(m.compare(a,b,r)==(None,None),'second child probe')
        for name,entries in DISPATCH.items():
            check(set(entries)<=m.ee.visited,'unreached virtual calls for '+name)
        expected = {(tuple(q['start']),tuple(q['end']),q['radius']):q for q in reference['probes']}

        @lru_cache(None)
        def sweep(start,end,radius):
            original = expected[start,end,radius]
            ordinal,hit = m.compare(start,end,radius,floor=end[1]<start[1])
            check(ordinal is None and original['rooms']==[list(k) for k in m.ee.route],
                  'changed occupancy response')
            check((original['hit'] is None)==(hit is None),'changed hit status')
            if hit:
                ref = original['hit']
                check((ref['fraction'],ref['normal'],ref['kind'],ref['index'])==
                      (hit.fraction,list(hit.normal),hit.kind,hit.index),'changed room contact')
                return hit.fraction,hit.normal

        walk = StepWalk()
        def compare_record(result,record):
            check(json.loads(json.dumps(asdict(result)))==record,'changed walk result')
        for move in reference['moves']:
            result = walk.compare(tuple(move['start']),tuple(move['target']),sweep,flags=1)
            compare_record(result,move['result'])
        feet = tuple(reference['moves'][0]['start'])
        state = State(position=feet,floor=feet[1],flags=1)
        steps = 0
        for frame in reference['frames']:
            state,landing,history = walk.compare_process(state,200,sweep,cmd=Input(**frame['command']))
            compare_record(state,frame['state'])
            check(landing==frame['landing'] and len(history)==len(frame['substeps']),'landing or time')
            for actual,observed in zip(history,frame['substeps']):
                compare_record(actual,observed)
                steps += 1
        check(sweep.cache_info().currsize==len(expected),'incomplete contact replay')
        return dict(scope='Only the 14 static records owned by 0:206 and that room mesh. '
                    'Supplied handles, resident state, collision fields and dry controls.',
                    casts=casts,particle_misses=dict(start=a,end=b,radii=[0.,.1]),
                    dispatch={k:[f'{p:08x}' for p in v] for k,v in DISPATCH.items()},
                    rooms=[dict(zone=z,room=r,actors=ids) for (z,r),ids in sorted(m.rooms.items())],
                    probes=len(expected),substeps=steps,contact_steps=m.ee.steps,
                    placement_steps=m.placement.ee.steps,walk_steps=walk.m.steps)


if __name__=='__main__':
    report = audit()
    path = OUT/'contact_room.json'
    raw = (json.dumps(report,indent=2)+'\n').encode()
    if '--write' in sys.argv and not path.exists():
        path.write_bytes(raw)
    check(raw==path.read_bytes(),'room collision evidence changed')
    print(report['contact_steps'],'contact instructions,',report['probes'],'movement probes')
