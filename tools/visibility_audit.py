"""Check scalar visibility choices and sorted results against the linked EE words."""
from collections import Counter
import json
from pathlib import Path
import random
from struct import pack
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.visibility import Actor, raster, query, query_nearest, box_culled, sphere_culled, room_in_range
from tools.visibility_ee import (VisibilityEE, SCENE, CAMERA, FRAME, ORIGIN, CLIP, QUERY, ZONE,
                                 VARS, RASTER, LIGHT, SIZES, put_floats)


def expect(ok, msg):
    if not ok:
        raise ValueError(msg)


def audit():
    m = VisibilityEE()
    rng = random.Random(0x885da0)
    q, r, volume = Counter(), Counter(), Counter()
    point = lambda: tuple(rng.randrange(-12,13)/2 for _ in range(3))
    # Exercise all combinations of the low six flag bits, with controlled
    # thresholds. Actor origin and bounding-sphere center are independent.
    for i in range(1024):
        flags = i%64
        eye, position = point(), point()
        sphere = (*point(), rng.choice([0., 1., 2., 3.]))
        planes = [(*point(),rng.randint(-5,5)) for _ in range(i%4)]
        radius = rng.choice([4., 8., 50.])
        a = Actor(0x10000,flags,position,sphere,FRAME if i%17==0 else 3,
                  rng.choice([5.,10.,25.]), rng.choice([0,5]),i%3)
        m.reset(eye)
        m.clip(planes)
        m.actor(a)
        n = (0,127,128)[i%3]
        m.store(SCENE+0x1a88,n)
        m.draw_result = 0
        outcome = raster(a, FRAME, eye, planes, 100., n)
        r[outcome.reason] += 1
        r['shadow'] += int(outcome.shadow)
        expect(m.run(0x885da0,SCENE,CAMERA,a.handle,CLIP)==0,'RasterActor status')
        expect(m.read(a.handle+0x80)==outcome.stamp,'raster stamp')
        expect(m.read(SCENE+0x1a88)==n+outcome.shadow,'shadow capacity')
        if outcome.shadow:
            expect(m.read(SCENE+0x1888+4*n)==a.handle,'shadow identity')
        accepted = outcome.reason=='accepted'
        expect(m.calls==([(0x81f698,RASTER,17,37+a.sprite,1)] if accepted else []),'raster calls')
        if accepted:
            expect(m.scratch[:64]==m.mem[a.handle:a.handle+64],'identity camera')
            expect(m.scratch[0x200:0x210]==pack('<4f',*LIGHT),'lighting')
        # A nonzero primitive result requests a second pass. Exercise
        # that branch separately for every accepted case.
        if accepted:
            m.store(a.handle+0x80,a.stamp)
            m.draw_result = 1
            expect(m.run(0x885da0,SCENE,CAMERA,a.handle,CLIP)==0,'defer')
            ptr = m.read(SCENE+0x460)
            expect(m.read(SCENE+0x458)==1 and
                   m.mem[ptr:ptr+12]==pack('<3i',-1,a.handle,a.sprite),'deferred record')
            r['deferred_checked']+=1
        m.store(a.handle+0x80,a.stamp)
        filtered = i%7==1
        m.init_query(1,eye,radius,{a.handle} if filtered else set())
        result = query(a,FRAME,eye,planes,radius,filtered)
        q[result.reason] += 1
        expect(m.run(0x886fb0,SCENE,a.handle,ORIGIN,QUERY)==0,'QueryVisibleActor status')
        expect(m.read(a.handle+0x80)==result.stamp,'query stamp')
        expect(m.filters==([] if result.reason in ('duplicate','proxy') else [a.handle]),'filter order')
        expect(m.run(0x88ccb8,QUERY)==0,'EndQuery status')
        expect(m.handles()==([a.handle] if result.reason=='accepted' else []),'query acceptance')
        box = (*position,*(v+3 for v in position))
        put_floats(m,0x20000,box)
        c = box_culled(box,planes)
        expect(m.run(0x83c060,CLIP,0x20000)==c,'box test')
        expect(m.run(0x83c160,CLIP,a.handle+0x88)==sphere_culled(sphere,planes),'sphere test')
        # A lone visible actor at the camera makes the room range gate
        # observable independently of its geometry and clip planes.
        probe = Actor(0x10100,0,eye,(*eye,0.))
        m.actor(probe)
        m.room([probe],box,radius)
        m.clip([])
        m.calls.clear()
        visible = room_in_range(box,eye,radius)
        expect(m.run(0x8b10d0,ZONE,0,VARS)==0 and bool(m.calls)==visible,'room range')
        volume['outside_box_planes' if c else 'survives_box_planes']+=1
        volume['in_range' if visible else 'out_of_range']+=1

    counts = Counter()
    for repeat in range(120):
        m.reset()
        eye = point()
        radius = rng.choice([4.,8.,20.])
        actors = []
        # Integer pairs and repeated positions exercise equal-distance ties.
        for i in range(22):
            p = point() if i%4!=3 else actors[-1].position
            actor = Actor(0x10000+256*i, rng.choice([0,0,1,2,4]),p,(*p,1.))
            actors.append(actor)
            m.actor(actor)
        limit = repeat%10
        actors.extend((actors[2],actors[3],actors[5]))
        m.room(actors)
        m.init_query(limit,eye,radius)
        expected, stamps = query_nearest(actors,FRAME,eye,[],radius,limit)
        expect(m.run(0x87f7a8,SCENE,ORIGIN,QUERY)==0,'world query')
        expect(m.read(SCENE+0x544)==FRAME+1 and m.read(CLIP)==0,'world stamp and pop')
        expect(m.handles()==expected, f'query order at {repeat}, {m.handles()} vs {expected}')
        for ptr,stamp in stamps.items():
            expect(m.read(ptr+0x80)==stamp&0xffffffff,'room stamp')
        counts['cases']+=1
        counts['visits']+=len(actors)
        counts['returned']+=len(expected)

    sizes = {**SIZES,0x88bdf8:704,0x88c618:468}
    return dict(scope='Host arithmetic. Generated actor pools and planes. One supplied leaf and no portal recursion.',
                seed=0x885da0, cases=1024, raster=dict(r), query=dict(q), volume=dict(volume),
                room_query=dict(counts), steps=m.steps, distinct_pcs=len(m.visited),
                word_coverage={f'{pc:08x}':[sum(a in m.visited for a in range(pc,pc+sizes[pc],4)),
                                           sizes[pc]//4] for pc in
                               (0x885da0,0x886fb0,0x83c060,0x83c160,0x80b950,0x8b38d0,0x88bdf8,0x88c618)})


if __name__=='__main__':
    report = audit()
    data = (json.dumps(report,indent=2)+'\n').encode()
    path = ROOT/'analysis/visibility.json'
    if '--write' in sys.argv and not path.exists():
        path.write_bytes(data)
    expect(path.read_bytes()==data, 'visibility report changed')
    print(report)

