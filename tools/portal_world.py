"""Linked VIWorld portal entry, secondary volume traversal and ordered leaf visits."""
import argparse
import json
from pathlib import Path
import struct
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.scene_disc import NODE, LEAF, MASK, load_world
from tools.portal import side,f,lava_rooms,traverse,Traversal
from tools.portal_oracle import PortalEE,ZONE,VIEW,CAMERA,STACK,ROOMS,check
from tools.map_systems import OUT

WORLD = 0x8000
RANGES = ((0x83ac30,0x83b270),(0x8aaa70,0x8aaa94),(0x8ab928,0x8abdc8),
          (0x8ad450,0x8ad578),(0x8adab0,0x8ae098),(0x8aff88,0x8b0248),
          (0x8b1530,0x8b15e8),(0x8b3588,0x8b3840))


def leaf(tree,eye):
    token = 0 if tree.nodes else LEAF
    while not token & LEAF:
        *plane,plus,minus = NODE.unpack_from(tree.nodes,24*(token&MASK))
        token = plus if side(eye,plane)>=0 else minus
    return token&MASK


def ordered(tree,eye,vertices,radius,query):
    pending = [0 if tree.nodes else LEAF]
    while pending:
        token = pending.pop()
        index = token & MASK
        if token & LEAF:
            yield index
            continue
        *plane,plus,minus = NODE.unpack_from(tree.nodes,index*24)
        center = side(eye,plane)
        if query and abs(center)>radius:
            pending.append(plus if center>0 else minus)
            continue
        distances = [side(pt,plane) for pt in vertices]
        # Query uses the last vertex's side after its loop. Rendering tests
        # the camera again. In both cases traversal visits the far side first.
        order = distances[-1] if query else center
        children = []
        if max(distances)>0:
            children.append(plus)
        if min(distances)<=0:
            children.append(minus)
        pending.extend(children if order>=0 else reversed(children))


def shape(eye,radius,query):
    x,y,z=eye
    if query:
        lo,hi = ([f(a+offset) for a in eye] for offset in (-radius,radius))
        corners = tuple(tuple((hi if n>>i&1 else lo)[i] for i in range(3)) for n in range(8))
        caps = []
        for i in range(3):
            a = [0.,0.,0.]
            a[i]=1.
            caps.append((*a,-hi[i]))
            caps.append((*(-v for v in a),lo[i]))
        return tuple(caps),corners
    # Controlled +X, square frustum, 90 degree field of view.
    far = (1.,0.,0.,-f(x+radius))
    sides = ((-1.,1.,0.,f(x-y)),(-1.,-1.,0.,f(x+y)),(-1.,0.,1.,f(x-z)),(-1.,0.,-1.,f(x+z)))
    corners = tuple((f(x+radius),f(y+a*radius),f(z+b*radius)) for a,b in ((1,1),(1,-1),(-1,-1),(-1,1)))
    return (far,*sides),(eye,*corners)


class WorldEE(PortalEE):
    sequence = 10
    def __init__(self,world):
        super().__init__()
        self.words.update({i:self.read(i) for a,b in RANGES for i in range(a,b,4)})
        self.store(WORLD+0x4c,ZONE)
        pos = 0x110000
        for address,tree in [(WORLD+0x34,world.tree)]+[
                (ZONE+0x44+0x250*i,z.tree) for i,z in enumerate(world.zones)]:
            split = pos+len(tree.nodes)
            end = split+len(tree.leaves)
            check(end<0x180000,'world tree capacity')
            self.mem[pos:end]=tree.nodes+tree.leaves
            struct.pack_into('<4I',self.mem,address,len(tree.nodes)//24,pos,
                             len(tree.leaves)//tree.stride,split)
            pos = (end+15)&~15

    def execute(self,start,query):
        self.visits = []
        self.store(WORLD+0x44,self.sequence)
        self.store(STACK,0)
        self.store(STACK+24,0)
        if not query:
            for j,plane in enumerate(self.initial[0]):
                struct.pack_into('<4f',self.mem,CAMERA+0x1a0+16*j,*plane)
            for j,v in enumerate(self.initial[1][1:]):
                struct.pack_into('<3f',self.mem,CAMERA+0x160+12*j,*v)
        return self.run(0x8adbd8 if query else 0x8ab9c8,WORLD,VIEW,step_limit=2000000)

    def service(self,pc,r,fregs):
        if pc in (0x8b0248,0x8b3840):
            delta = r[4]-ZONE
            check(delta in (0,0x250) and r[6]==VIEW, "leaf args")
            self.visits.append((self.read(VIEW),delta//0x250,r[5]))
            r[2] = 0
        elif pc==0x8b02d8:
            r[2] = 0
        else:
            super().service(pc,r,fregs)


class LeafEE(PortalEE):
    """Feed recorded volume leaves through the stamp and flag tests in isolation."""
    def __init__(self):
        super().__init__()
        self.words = {pc:self.read(pc) for a,b in ((0x8b0248,0x8b02d8),(0x8b3840,0x8b38d0))
                      for pc in range(a,b,4)}
        self.store(ZONE+0x50,0x110000)

    def service(self,pc,r,fregs):
        check(pc==(0x8b38d0 if self.query else 0x8b10d0) and r[4]==ZONE and r[6]==VIEW,
              "room callback")
        self.calls.append((self.read(VIEW),r[5]))
        r[2] = 0

    def replay(self,world,rooms,row,restrict):
        self.query = row['query']
        self.calls = []
        tree = world.zones[0].tree
        self.mem[0x110000:0x110000+len(tree.leaves)] = tree.leaves
        for i,r in rooms.items():
            self.store(ROOMS+120*i,r.flags)
            self.store(ROOMS+120*i+0x20,0)
        self.store(VIEW+(0x38 if self.query else 0x2c),int(restrict))
        targets = tree.targets()
        expected,seen = [],set()
        for stamp,zone,index in row['leaves']:
            check(zone==0,'expected first zone')
            self.store(VIEW,stamp)
            room = targets[index]
            if (stamp,room) not in seen and (rooms[room].flags&1 or not restrict):
                expected.append((stamp,room))
            seen.add((stamp,room))
            status = self.run(0x8b3840 if self.query else 0x8b0248,ZONE,index,VIEW)
            check(status==0 and self.read(ROOMS+120*room+0x20)==stamp,"room traversal stamp")
        check(self.calls==expected,"room callback order")
        return self.calls


def compare_world(cpu,world,rooms,eye,query,radius,actors):
    eye = tuple(map(f,eye))
    zone = world.tree.targets()[leaf(world.tree,eye)]
    check(zone==0,"primary zone 0 only")
    start = world.zones[0].tree.targets()[leaf(world.zones[0].tree,eye)]
    initial = cpu.initial = shape(eye,radius,query)
    outside = rooms[start].flags & 1
    if outside:
        expected = Traversal(events=[('world',1)])
    else:
        expected = traverse(rooms,start,eye,actors,query,radius,initial[0],far=initial[0][0])
    # Dispatch each accepted world fallback through the same volume as its caller.
    sequence,visits,volumes = 10,[],[initial]
    events = []
    v = iter(expected.volumes)
    for event in expected.events:
        if event[0]=='enter':
            volumes.append(next(v))  # these eye positions stay away from the near bypass
        if event[0]!='world':
            events.append(event)
            continue
        if not query:
            if sequence>10:
                continue
            if not outside:
                volumes.append(initial)
        verts = volumes[-1][1]
        for w in ordered(world.tree,eye,verts,radius,query):
            z = world.tree.targets()[w]
            for i in ordered(world.zones[z].tree,eye,verts,radius,query):
                visits.append((sequence,z,i))
        sequence += 1
    actual = cpu.walk(rooms,start,eye,actors=actors,query=query,radius=radius)
    check(actual.status==0 and not actual.active and actual.depth==0,"restoring outer stack")
    check(actual.events==events and actual.actor_planes==expected.actor_planes,"outer order or planes")
    check(actual.volumes==volumes,"outer clip volumes")
    check(cpu.read(WORLD+0x44)==sequence and cpu.read(VIEW+(0x34 if query else 0x28))==
          int(not query and sequence>10),"world gate or sequence")
    check(cpu.visits==visits,"ordered volume leaves")
    return dict(eye=eye,query=query,radius=radius,room=start,sprites=actual.sprites,actors=actual.actors,
                volume_passes=sequence-10,leaves=visits)


def audit():
    world,rooms=load_world(),lava_rooms()
    cpu = WorldEE(world)
    actors = {i:[i*10] for i in rooms if rooms[i].portals or i==206}
    runs = [compare_world(cpu,world,rooms,eye,q,r,actors)
            for eye in [(4600.,0.,4800.),(4630.,-60.,5128.),(5434.,48.,5295.),(4600.,-59.,5123.)]
            for q in (False,True) for r in (32.,400.)]
    return dict(runs=runs,steps=cpu.steps,pcs=len(cpu.visited),
                volume_leaf_calls=sum(len(row['leaves']) for row in runs),
                scope='LAVASTM world and two zone trees. Controlled camera, callbacks and actor handles. '
                      'Fallback passes stop at RenderLeaf or QueryVisibleLeaf.')


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true',help='save when absent')
    args=cli.parse_args()
    report=audit()
    data=(json.dumps(report,indent=2)+'\n').encode()
    path=OUT/'portal_world.json'
    if args.write and not path.exists():
        path.write_bytes(data)
    check(path.read_bytes()==data, "portal world result changed")
    print(report['volume_leaf_calls'],'secondary leaf calls,',report['steps'],'EE steps',report['pcs'],'PCs')

