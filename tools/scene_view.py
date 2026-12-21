"""Feed verified EE occupancies into linked world, room and actor visibility routines.

The address spaces are separate. Transfer the actual occupancy records, matrix,
bounds and ordered clip planes. Keep scene and actor stamps explicit.
"""
from collections import Counter
import argparse
import json
from pathlib import Path
import struct
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.map_systems import Evidence, OUT, check
from tools.scene_disc import load_world
from tools.scene_compare import library, Comparison
from tools.scene_oracle import actor, SCENE, LOCATION, ANGLES
from tools.portal import lava_rooms
from tools.portal_world import WorldEE, shape, leaf
from tools.portal_oracle import ROOMS, VIEW, ZONE, SCENE as PORTAL_SCENE
from tools.visibility import Actor, raster, query
from tools import visibility_ee as vis


class PlacedWorld(WorldEE):
    """Run the fallback leaf AND room code within the same portal walk."""
    def __init__(self,world):
        super().__init__(world)
        for lo,hi in ((0x8b0248,0x8b02d8),(0x8b3840,0x8b38d0)):
            self.words.update({pc:self.read(pc) for pc in range(lo,hi,4)})

    def setup_rooms(self,rooms,actors,loaded):
        super().setup_rooms(rooms,{},loaded)
        m=self.placement
        # All tested views stay in zone zero. Preserve the guest allocation
        # addresses of the 32-byte links. Actor pointers are opaque here.
        for ptr in m.live:
            check(0x5000<=ptr<0x8000 and m.node(ptr)[0]==0,'view link address')
            self.mem[ptr:ptr+32]=m.mem[ptr:ptr+32]
        for index in rooms:
            dst,src=ROOMS+120*index,m.rooms[0,index]
            self.mem[dst+0x68:dst+0x70]=m.mem[src+0x68:src+0x70]
            self.store(dst+0x20,m.read(src+0x20))
        self.store(PORTAL_SCENE+0x544,m.read(SCENE+0x544))
        self.store(VIEW+(0x38 if self.querying else 0x2c),1)

    def view(self,placed,rooms,eye,querying,radius):
        self.placement=placed
        # Both independent views start at the next world stamp after placement.
        self.sequence=placed.read(SCENE+0x48)
        self.querying=querying
        self.initial=shape(eye,radius,querying)
        trace=self.walk(rooms,0,eye,query=querying,radius=radius)
        check(trace.status==0 and not trace.active and trace.depth==0,'world return')
        return trace


def call_visibility(cpu,m,trace,eye,radius,querying):
    frame=m.read(SCENE+0x544)
    cpu.reset(eye,frame)
    table={}
    for _,_,i in m.records():
        ptr=actor(i)
        if ptr in table:
            continue
        # The receiving fixture reserves 0x10000.. for actor fields.
        a=Actor(0x10000+i*0x200,m.read(ptr+0x40),struct.unpack_from('<3f',m.mem,ptr+0x44),
                struct.unpack_from('<4f',m.mem,ptr+0x88),stamp=0,distance=radius,sprite=i)
        table[ptr]=a
        cpu.actor(a)
        cpu.mem[a.handle:a.handle+64]=m.mem[ptr:ptr+64]
    if querying:
        cpu.init_query(len(table),eye,radius,set())
    outcomes=[]
    for ptr,planes in zip(trace.actors,trace.actor_planes,strict=True):
        a=table[ptr]
        cpu.clip(planes)
        if querying:
            expected=query(a,frame,eye,planes,radius)
            status=cpu.run(0x886fb0,vis.SCENE,a.handle,vis.ORIGIN,vis.QUERY)
        else:
            expected=raster(a,frame,eye,planes)
            count=len(cpu.draw_matrices)
            status=cpu.run(0x885da0,vis.SCENE,vis.CAMERA,a.handle,vis.CLIP)
            accepted=expected.reason=='accepted'
            check(len(cpu.draw_matrices)==count+accepted,'raster matrix count')
            if accepted:
                # Identity multiplication can turn -0 into +0.
                check(struct.unpack('<16f',cpu.draw_matrices[-1])==struct.unpack_from('<16f',m.mem,ptr),
                      'placement matrix at draw')
        check(status==0 and cpu.read(a.handle+0x80)==(expected.stamp&0xffffffff),'actor visit')
        outcomes.append(dict(id=a.sprite,planes=len(planes),decision=expected.reason))
        a.stamp=expected.stamp
    if querying:
        check(cpu.run(0x88ccb8,vis.QUERY)==0,'query end')
        accepted=[a.handle for a in table.values() if a.stamp==frame and
                  any(e['id']==a.sprite and e['decision']=='accepted' for e in outcomes)]
        check(sorted(cpu.handles())==sorted(accepted),'query result handles')
    return outcomes


def actor_snapshot(m,i):
    ptr=actor(i)
    return dict(id=i,position=struct.unpack_from('<3f',m.mem,ptr+0x44),
                hpr=struct.unpack_from('<3f',m.mem,ptr+0x50),flags=m.read(ptr+0x40),
                sphere=struct.unpack_from('<4f',m.mem,ptr+0x88),
                rooms=[r for z,r,j in m.records() if i==j and z==0])


def audit():
    evidence,world,rooms=Evidence(),load_world(),lava_rooms(0)
    viewer=PlacedWorld(world)
    visible=vis.VisibilityEE()
    frames=[]
    totals=Counter()
    def capture(m,label,eye,radius):
        start=world.zones[0].tree.targets()[leaf(world.zones[0].tree,eye)]
        frame=dict(label=label,eye=eye,room=start,radius=radius,
                   actors=[actor_snapshot(m,i) for i in sorted({j for _,_,j in m.records()})])
        for querying in (False,True):
            t=viewer.view(m,rooms,eye,querying,radius)
            events=call_visibility(visible,m,t,eye,radius,querying)
            name='query' if querying else 'render'
            totals.update(name+'_'+event['decision'] for event in events)
            frame[name]=dict(sprites=t.sprites,actor_calls=events,
                             passages=[e[1:] for e in t.events if e[0]=='enter'])
        frames.append(frame)

    with library() as lib:
        placement=Comparison(lib,evidence,world)
        m=placement.ee
        # The motion oracle records both setter inputs. Its unrelated actor
        # flag bits and handle are not reused as a retail equipment fixture.
        motion=json.loads((OUT/'actor_motion.json').read_bytes())['frames']
        placement.move(0,motion[0]['position'],motion[0]['intermediate_hpr'],motion[0]['scale'])
        for f in motion:
            p=f['position']
            check(placement.move(0,p,op=LOCATION)[0]==0,'location commit')
            check(struct.unpack_from('<3f',m.mem,actor(0)+0x50)==tuple(f['intermediate_hpr']),'intermediate angles')
            check(placement.move(0,h=f['hpr'],op=ANGLES)[0]==0,'angle commit')
            capture(m,str(f['ms'])+' ms',(5420.,48.,5295.),64.)
        # Place two actors by the doors, another inside 491 and one beyond
        # the first portal volume. Their memberships come from UpdateActor.
        points=[(4605.,-3.,4800.),(4625.,-3.,4801.),(4625.,-4.,4797.),(4600.,-1.,4689.)]
        for i,p in enumerate(points):
            placement.move(i,p,(.1*i,-.2,.4))
        for hidden in (False,True):
            check(m.run(0x882b20,SCENE,actor(1),int(not hidden))==0,'visibility write')
            check(m.run(0x882b50,SCENE,actor(1))==int(not hidden),'visibility read')
            capture(m,'Doorway '+('hidden' if hidden else 'visible'),(4600.,0.,4800.),400.)
        capture(m,'Lower passage',(4600.,-59.,5123.),400.)
    return dict(scope='Controlled positions, range and camera. Separate linked EE fixtures for placement, world traversal and actor dispatch. Identity view matrix at final raster callback.',
                counts=dict(totals),steps=dict(placement=m.steps,traversal=viewer.steps,visibility=visible.steps),
                frames=frames)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    report=audit()
    data=(json.dumps(report,indent=2)+'\n').encode()
    path=OUT/'scene_views.json'
    if args.write and not path.exists():
        path.write_bytes(data)
    check(path.read_bytes()==data,'scene view changed')
    print(len(report['frames']),'views',report['counts'],report['steps'])
