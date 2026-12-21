"""Play through two neighboring rooms on linked EE code and the C11 controller."""
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.combined_scene import Scene, ROOMS, SCENE, REFS, index, handle
from tools.map_systems import Evidence, check
from tools.movement_step import State, Input
from tools.native_capsule import library
from tools.room_trace import DIGEST
from tools.scene_physics_audit import save

EYES = [5471.5]*12+[5486.]*10+[5517.]+[5471.5]*10+[5455.5]
GRID = (3,5,10,12,22,23,33,34)
FRAMES = (12,13,*range(22,35))


def label(s,i):
    if i in s.active:
        j,n = s.active[i]
        return f'{j}/{n}'
    return next(k for k,v in s.names.items() if i==v)


def snapshot(s,tick,x,events):
    m = s.ee
    sources = {}
    for slot in sorted(set(s.bound.values())):
        ptr = m.sprite(slot)
        key = f'{m.read(ptr):08x}'
        sources[key] = dict(slot=slot,refs=m.read(ptr+4))
    links = m.records()
    return dict(tick=tick,eye_x=x,rooms={str(j):dict(flags=m.read(m.rooms[0,j]),
                slot=s.resident.get(j)) for j in ROOMS},proxies=len(s.active)-len(s.bound),
                replaced=len(s.bound),links=len(links),sources=sources,
                actors=[label(s,index(a)) for a in m.handles()],
                order={str(j):[label(s,i) for _,r,i in links if j==r] for j in ROOMS},
                opens=[f'{row[1]:08x}' for row in events if row[0]=='open'],
                events=Counter(row[0] for row in events),
                refmap=m.read(m.read(REFS)+4))


def cast(s,j,n,r,**kw):
    u,v,w = s.ee.statics[j][n].placement[:3]
    h = s.cast((u,v+6,w),(u,v-2,w),r,**kw)
    i = h.reply.actor
    name = 'miss'
    if h.reply.hit:
        name = label(s,i) if i!=-1 else f'ground/{h.room}'
    return dict(site=f'{j}/{n}',radius=r,winner=name,slot=h.slot,
                fraction=h.reply.fraction,normal=list(h.reply.normal))


def walk(s,tick):
    state,landing,calls = s.frame(96,Input(forward=1.,run=True))
    limits = iter(s.limits)
    solids = []
    for q in calls:
        if q[0]!='solid':
            check(q[0]=='flags' and q[2]==0,'dry control')
            continue
        pc,limit = next(limits)
        hit = q[5]
        name = 'miss'
        if hit:
            name = label(s,index(hit[4])) if len(hit)>4 else 'ground'
        solids.append(dict(pc=f'{pc:08x}',limit=limit,start=q[1],end=q[2],
                           radius=q[3],route=q[4],winner=name,
                           hit=hit[:4] if hit else None))
    check(next(limits,None) is None,'unmatched cast')
    return dict(tick=tick,position=state.position,flags=state.flags,landing=landing,
                substeps=[asdict(v) for v in s.p.substeps],solids=solids,
                samples=sum(q[0]=='flags' for q in calls))


def audit():
    with library() as lib:
        s = Scene(lib)
        m = s.ee
        check(sha256(m.data).hexdigest()==DIGEST,'LAVASTM version')
        sites = {f'{j}/{n}':dict(key=f'{rec.key:08x}',placement=rec.placement,
                                 tag=f'{m.types[rec.key]:04x}')
                 for j in ROOMS for n,rec in enumerate(m.statics[j])}
        u,v,w = m.statics[206][1].placement[:3]
        p = (u,v+.3,w)
        s.place('lead',(u,v+.3,w+1.25))
        s.place('runner',p)
        s.start('runner',State(position=p,flags=1,floor=p[1]))
        ticks,grids,frames,controls = [],[],[],[]
        for tick,x in enumerate(EYES,1):
            events = s.tick(x)
            if tick==24:
                s.place('lead',(u+4,v+.3,w+1.25))
            if tick in GRID:
                probes = [cast(s,j,n,r) for j in ROOMS for n in range(len(m.statics[j]))
                          for r in (0.,.6)]
                grids.append(dict(tick=tick,casts=probes))
            if tick in (12,23,33):
                controls.append(dict(tick=tick,plain=cast(s,206,1,.6),
                                     exclude=cast(s,206,1,.6,exclude='runner'),
                                     floor=cast(s,206,1,.6,floor=True)))
            if tick in FRAMES:
                frames.append(walk(s,tick))
            row = snapshot(s,tick,x,events)
            row['positions'] = {k:list(s.host.actors[i].location) for k,i in s.names.items()}
            ticks.append(row)
        stages = []
        s.drain()
        for name in ('lead','runner'):
            stages.append([m.read(m.sprite(s.source)+4),m.read(m.read(REFS)+4)])
            s.release(name)
        stages.append([m.read(m.sprite(s.source)+4),m.read(m.read(REFS)+4)])
        s.finish()
        stages.append([m.read(SCENE+0x3e4),m.read(SCENE+0x414)])
        return dict(scope='Linked Stream, replacement, controller and contacts. Supplied eye, '
                    'read readiness, empty character attachment map, no raster.',
                    archive=DIGEST,linked=Evidence().hashes['linked.elf'],
                    instructions=dict(scene=m.steps,physics=s.p.steps),
                    counts=s.counts,teardown=stages,sites=sites,ticks=ticks,grids=grids,
                    controls=controls,frames=frames)


if __name__=='__main__':
    report = audit()
    save('combined',report)
    print(report['instructions'],report['counts'],report['teardown'])
