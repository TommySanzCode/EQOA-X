"""World and zone BSP flags, point samples and VIEnvRay transition tests."""
import json
from pathlib import Path
import struct
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.contact import START, END, PROBE
from tools.contact_scene import SCENE, SceneSweep
from tools.collision_geometry import room206
from tools.map_systems import Evidence, OUT, check
from tools.movement import dot, f, point, normalize, length, vec, difference
from tools.movement_step import StepWalk, State, Input
from tools.pose_oracle import real
from tools.scene_disc import NODE, LEAF, MASK


def pieces(world,start,end):
    """Split exactly at planes. Preserve the first position in each visited leaf."""
    def visit(tree,token,a,b,z=None):
        index = token & MASK
        if token & LEAF:
            if z is None:
                zone, = struct.unpack_from('<I',tree.leaves,index*4)
                sub = world.zones[zone].tree
                yield from visit(sub,0 if sub.nodes else LEAF,a,b,zone)
            else:
                room,flags = struct.unpack_from('<II',tree.leaves,index*8)
                yield z,room,index,flags,a
            return
        *n,d,front,back = NODE.unpack_from(tree.nodes,index*24)
        u,v = f(dot(a,n)+d),f(dot(b,n)+d)
        if u>=0 and v>=0:
            yield from visit(tree,front,a,b,z)
        elif u<=0 and v<=0:
            yield from visit(tree,back,a,b,z)
        else:
            mid = point(a,b,f(u/f(u-v)))
            near,far = (front,back) if u>0 else (back,front)
            yield from visit(tree,near,a,mid,z)
            yield from visit(tree,far,mid,b,z)

    yield from visit(world.tree,0 if world.tree.nodes else LEAF,vec(start),vec(end))


def query(world,start,end,mask,transition):
    a,b = vec(start),vec(end)
    delta = difference(b,a)
    direction = normalize(delta)
    inv = f(1./length(delta)) if length(delta) else 0.
    last = None
    for z,room,leaf,flags,p in pieces(world,a,b):
        flags &= mask
        if flags==last:
            continue
        accepted = last is not None if transition else bool(flags)
        if accepted:
            t = f(f(dot(p,direction)-dot(a,direction))*inv)
            return True,t,flags
        last = flags
    return False,1.,last


class Env(SceneSweep):
    def __init__(self):
        e = Evidence()
        super().__init__(room206(),e)
        for lo,hi in ((0x880668,0x8806d0),(0x881710,0x881750),(0x8ad450,0x8ad898),
                      (0x8b1530,0x8b15e4),(0x8b2e98,0x8b3298),(0x84d2c8,0x84d4d0),
                      (0x816cd0,0x816d78)):
            self.words.update({pc:e.read(pc) for pc in range(lo,hi,4)})
        check(self.read(0x90702c)==0x84d4c0 and self.read(0x907044)==0x84d428,'environment tables')

    def flags(self,p):
        struct.pack_into('<3f',self.mem,START,*p)
        actual = self.run(0x880668,SCENE,START)
        leaf, = pieces(self.world,p,p)
        check(actual==leaf[3],'GetEnvFlags')
        return actual

    def cast(self,start,end,mask=15,transition=True):
        for p,v in ((START,start),(END,end)):
            struct.pack_into('<3f',self.mem,p,*v)
        self.run(0x84d2c8,PROBE)
        self.store(PROBE+0x3c,0x907020 if transition else 0x907038)
        self.run(0x84d320,PROBE,START,END,mask)
        hit = self.run(0x881710,SCENE,PROBE)
        result = bool(hit),real(self.read(PROBE+0x38)),self.read(PROBE+0x30)
        expected = query(self.world,start,end,mask,transition)
        check(result==expected,f'VIEnvRay {result} vs {expected}, {start}, {end}')
        return result


def audit():
    from collections import Counter
    from tools.movement import CENTER, ENV, shift
    m = Env()
    histogram = Counter()
    for x in range(4050,8050,100):
        for z in range(4050,5951,100):
            hit,_,flags = m.cast((x,200,z),(x,-200,z))
            histogram[str(flags) if hit else 'miss'] += 1
    rays = []
    for a,b in [((4750,200,4250),(4750,-200,4250)),((4420,200,4990),(4420,-200,4990)),
                ((4750,-36,4250),(7200,-36,4250)),((5434,23,5295),(5434,23,5295))]:
        for start,end in ((a,b),(b,a)):
            for mask in (0,2,4,15):
                for trans in (False,True):
                    result = m.cast(start,end,mask,trans)
                    rays.append(dict(start=start,end=end,mask=mask,transition=trans,result=result))
    walk = StepWalk()
    reference = json.loads((OUT/'contact.json').read_bytes())['walk']
    measured = {(tuple(p['start']),tuple(p['end']),p['radius']):p['hit'] for p in reference['probes']}

    def sweep(a,b,r):
        hit = measured[a,b,r]
        if hit:
            return hit['fraction'],tuple(hit['normal'])

    count = 0
    feet = tuple(reference['moves'][0]['start'])
    state = State(position=feet,flags=1,floor=feet[1])
    for frame in reference['frames']:
        state,_,hist = walk.compare_process(state,200,sweep,cmd=Input(**frame['command']))
        check(len(walk.environment)==len(hist)*4,'four flags per substep')
        check(all(m.flags(p)==0 for p in walk.environment),'dry samples differed')
        count += len(walk.environment)
    boundary = []
    for x,z,flag in ((4750,4250,4),(4420,4990,2)):
        leaf = next(q for q in pieces(m.world,(x,200,z),(x,-200,z)) if q[3]==flag)
        for offset in (-.05,.05):
            pos = shift(leaf[4],offset-CENTER)
            center = shift(pos,CENTER)
            a,b = shift(center,ENV),shift(center,-ENV)
            hit,t,found = m.cast(a,b)
            check(hit and found==flag,'expected transition')
            # Use the actual queried sample positions to provide the four answers
            # on a second pass, then require those positions to remain identical.
            def run(samples):
                return walk.compare(pos,pos,lambda *_: None,flags=16 if flag==4 else 64,
                                    env_fraction=t,samples=samples)
            run((0,0,0,0))
            points = walk.environment.copy()
            values = tuple(map(m.flags,points))
            result = run(values)
            check(walk.environment==points,'environment points changed')
            boundary.append(dict(zone=leaf[0],room=leaf[1],leaf=leaf[2],offset=offset,start=a,end=b,
                                 fraction=t,points=points,samples=values,flags=result.flags))
    return dict(scope='LAVASTM zone flags and VITransEnvRay. Boundary examples omit solid geometry.',
                columns=histogram,room_walk_samples=count,boundaries=boundary,
                rays=rays,steps=m.steps,addresses=len(m.visited))


if __name__=='__main__':
    result = audit()
    path = OUT/'contact_environment.json'
    payload = (json.dumps(result,indent=2)+'\n').encode()
    if '--write' in sys.argv and not path.exists():
        path.write_bytes(payload)
    check(payload==path.read_bytes(),'environment evidence changed')
    print(result['columns'],result['room_walk_samples'],'walk points',result['steps'],'EE steps')
