"""Differential replay of the original controller, solid sweeps and liquid queries."""
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.contact import library
from tools.map_systems import Evidence, check, OUT
from tools.movement_step import State, Input
from tools.room_trace import DIGEST
from tools.scene_physics import ScenePhysics, WALK, vec

PREDICATES = dict(IsUnderWater=0x8a2010, IsUnderLiquid=0x8a2028,
                  IsAtLiquidSurface=0x8a2050, IsInLava=0x8a2060,
                  IsInSlime=0x8a2078, IsInMud=0x8a2090)
# Both original columns plus a nearby point with a floor in each liquid.
SITES = ((491,2,64,-55.96994400024414,(4420.,4990.),(4426.5,4991.),3479),
         (975,4,16,-30.92129135131836,(4750.,4250.),(4766.8,4368.9),2))


def liquids(bits):
    return dict(IsUnderWater=bits&12==4,
                IsUnderLiquid=bool(bits&0x854) and not bits&0x10a8,
                IsAtLiquidSurface=bool(bits&0x10a8),
                IsInLava=bool(bits&48),IsInSlime=bool(bits&192),IsInMud=bool(bits&0x1800))


def predicates(cpu):
    counts = Counter()
    for i in range(256):
        flags = (i&63)<<2 | (i>>6)<<11
        for extra in (0,0x2703):
            cpu.store(WALK+0xf8,flags|extra)
            actual = {name:cpu.run(pc,WALK) for name,pc in PREDICATES.items()}
            check(actual==liquids(flags),f'liquid predicates {flags|extra:x}')
            counts.update(actual)
    return dict(states=512,addresses=PREDICATES,positive=counts)


def trace(m):
    """Only triangle identity is host attribution. Query values come from the EE."""
    solids = iter(m.triangles)
    for kind,*args in m.ee.calls:
        if kind=='solid':
            start,end,radius,route,hit = args
            yield dict(kind=kind,start=start,end=end,radius=radius,route=route,
                       hit=hit,triangle=next(solids))
        elif kind=='environment':
            start,end,status,fraction,mask = args
            yield dict(kind=kind,start=start,end=end,hit=status,fraction=fraction,mask=mask)
        else:
            yield dict(kind=kind,point=args[0],value=args[1])


def boundary(m,site,on_floor):
    room,mask,flags,y,old,near,triangle = site
    x,z = near if on_floor else old
    samples = []
    for offset in (-.05,0.,.05):
        p = vec((x,y-1.2+offset,z))
        result = m.move(p,p,flags,velocity=(0.,1.,0.))
        events = list(trace(m))
        first = events[0]
        check(first['kind']=='environment' and first['hit'] and first['mask']==mask,
              'missing environmental transition')
        hits = [t[:2] for t in m.triangles if t]
        check(set(hits)==({(room,triangle)} if on_floor else set()),'unexpected floor')
        check([q['kind'] for q in events[-4:]]==['flags']*4,'final point queries')
        samples.append(dict(offset=offset,feet=p,move=asdict(result),events=events,
                            predicates=liquids(result.flags)))
    runs = []
    command = Input(forward=1.,run=True)
    for remote in (False,True):
        s = State(position=p,flags=flags,floor=p[1])
        frames = []
        for i in range(3):
            s = m.frame(s,96,command,remote,resume=i>0)
            frames.append(dict(state=asdict(s),landing=m.ee.read(WALK+0x118),
                               substeps=list(map(asdict,m.ee.substeps)),events=list(trace(m))))
        runs.append(dict(remote=remote,ms=96,command=asdict(command),start=p,frames=frames))
    return dict(room=room,mask=mask,start_flags=flags,boundary=y,on_floor=on_floor,
                samples=samples,runs=runs)


def baseline(m):
    data = (OUT/'contact.json').read_bytes()
    ref = json.loads(data)['walk']
    feet = tuple(ref['moves'][0]['start'])
    state = State(position=feet,floor=feet[1],flags=1)
    counts = Counter()
    steps = 0
    for i,frame in enumerate(ref['frames']):
        state = m.frame(state,200,Input(**frame['command']),resume=i>0)
        check(m.ee.read(WALK+0x118)==frame['landing'],'206 landing')
        check(json.loads(json.dumps(asdict(state)))==frame['state'],'206 frame')
        check(json.loads(json.dumps(list(map(asdict,m.ee.substeps))))==frame['substeps'],
              '206 substeps')
        steps += len(m.ee.substeps)
        counts.update(q[0] for q in m.ee.calls)
        check(all(q[2]==0 for q in m.ee.calls if q[0]=='flags'),'206 dry route')
    return dict(contact_sha256=sha256(data).hexdigest(),frames=i+1,substeps=steps,queries=counts)


def audit():
    with library() as lib:
        m = ScenePhysics(lib,[206,491,929,975,1003])
        checks = predicates(m.ee)
        sites = [boundary(m,site,floor) for site in SITES for floor in (False,True)]
        control = baseline(m)
        counts = Counter()
        for site in sites:
            cases = site['samples']+[frame for run in site['runs'] for frame in run['frames']]
            for case in cases:
                counts.update(q['kind'] for q in case['events'])
                for q in case['events']:
                    if q['kind']=='solid':
                        check(all(z==0 and i in m.resident for z,i in q['route']),'missing mesh')
        return dict(archive=DIGEST,linked=Evidence().hashes['linked.elf'],
                    scope='Room meshes only. No actors. Seeded positions, velocities and clocks.',
                    meshes={i:dict(sprite=s.key,offset=s.offset,slot=s.slot,
                                   sha256=sha256(s.data.arrays).hexdigest())
                            for i,s in m.surfaces.items()},predicates=checks,
                    baseline=control,queries=counts,sites=sites,
                    instructions=m.ee.steps,distinct_pcs=len(m.ee.visited))


def save(name,report):
    path = OUT/(name+'.json')
    data = (json.dumps(report,indent=2)+'\n').encode()
    if '--write' in sys.argv and not path.exists():
        path.write_bytes(data)
    check(data==path.read_bytes(),name+' evidence changed')


if __name__=='__main__':
    report = audit()
    save('scene_physics',report)
    print(report['baseline'],report['queries'],report['instructions'],'EE instructions')
