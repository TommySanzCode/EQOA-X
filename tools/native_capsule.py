"""Compare the C11 capsule and scene callbacks against linked SUPPORT instructions."""
from collections import Counter
from contextlib import contextmanager
import ctypes as c
import random
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools import contact, scene_compare, world_query
from tools.character_contact import CharacterScene, SPRITE, FILTER, ZERO, add, handle
from tools.collision_geometry import room206
from tools.contact import Probe, Vec
from tools.contact_scene import SCENE
from tools.map_systems import check
from tools.pose_oracle import bits
from tools.scene_compare import F, I, P, U, Placement


class Shape(c.Structure):
    _fields_ = [('origin',Vec),('axis',Vec),('height',F),('radius',F)]


class Trace(c.Structure):
    _fields_ = [('count',U),('entries',U*4)]


class Character(c.Structure):
    _fields_ = [('shape',Shape),('flags',U),('stamp',U),('slot',I),('dead',I)]


class Characters(c.Structure):
    _fields_ = [('actors',P(Character)),('count',U),('excluded',I)]


PARTS = ('miss','side','base','top')


@contextmanager
def library():
    with world_query.library(extra=['src/eqoa_capsule.c']) as lib:
        lib.eqoa_capsule_default.argtypes = []
        lib.eqoa_capsule_default.restype = Shape
        lib.eqoa_capsule_local.argtypes = [P(Probe),P(Shape)]
        lib.eqoa_capsule_local.restype = I
        lib.eqoa_capsule_actor.argtypes = [P(Probe),P(Placement),P(Shape),U,I,I,I,P(U),U,P(Trace)]
        lib.eqoa_capsule_actor.restype = I
        lib.eqoa_capsule_query.argtypes = list(world_query.Actor._argtypes_)
        lib.eqoa_capsule_query.restype = I
        yield lib


class Combined:
    """Independent C lists and controller share all scene and character storage."""
    def __init__(self,lib,part):
        self.lib = lib
        self.world = world_query.World(lib,part,scene_compare.state(lib,part,count=2))
        self.world.bind(0,206,0,room206())
        self.scene = self.world.scene
        self.actors = (Character*2)()
        for i,a in enumerate(self.actors):
            a.shape = lib.eqoa_capsule_default()
            a.slot = i+1
            a.stamp = 0xffffffff
        self.people = Characters(self.actors,2,-1)
        self.world.query.user = c.cast(c.pointer(self.people),c.c_void_p)
        self.world.query.actor = world_query.Actor(('eqoa_capsule_query',lib))
        self.bounds = (F*6)(*scene_compare.character_box())

    def place(self,index,position,hpr=ZERO,scale=1.):
        a = self.scene.actors[index]
        a.location[:],a.hpr[:],a.scale = position,hpr,scale
        check(self.lib.eqoa_scene_update(self.scene,index,self.bounds)==0,'C actor update')
        return a

    def order(self,zone=0,room=206):
        chain = self.scene.zones[zone].rooms[room].actors
        return [i for _,_,i in scene_compare.chain(self.scene,chain,'_actor')]


class ComparedScene(CharacterScene):
    """Replay each EE query on the C world, capturing actor calls and stamp writes."""
    def __init__(self,lib,collision):
        super().__init__(collision,lib)
        self.native = n = Combined(lib,self.ee.world)
        self.visits = []
        self.dispatch_c = []
        self.actor_visits = []
        self.solids = []
        self.results = Counter()
        self.counts = Counter()
        self.shape = lib.eqoa_capsule_default()
        check(bytes(self.shape)==self.ee.mem[SPRITE+0x1148:SPRITE+0x1168],'default capsule')
        n.world.query.actor = world_query.Actor(self.traced)
        n.world.query.visit = world_query.Visit(lambda _,z,r:self.visits.append((z,r)))
        self.errors = []

    def place(self,location,hpr=ZERO,scale=1.,index=0):
        rooms = super().place(location,hpr,scale,index)
        n = self.native
        a = n.place(index,location,hpr,scale)
        check(bytes(a)==bytes(self.placement.host.actors[index]),'actor transform or links')
        for key in rooms:
            check(self.rooms[key]==n.order(*key),'room actor order')
        # CharacterScene projects the EE placement into a separate scene. Its
        # actor stamps start over after this projection. Match only that setup.
        n.scene.updates = self.ee.read(SCENE+0x544)
        for i in self.transforms:
            n.actors[i].stamp = 0
        return rooms

    def set_death(self,dead):
        super().set_death(dead)
        self.native.actors[0].dead = dead

    def traced(self,user,probe,i,placement,serial,floor,slot):
        # This callback forwards to compiled C. Report any exception outside ctypes.
        try:
            n = self.native
            a = n.actors[i]
            trace,stamp = Trace(),U(a.stamp)
            part = n.lib.eqoa_capsule_actor(probe,placement,a.shape,a.flags,a.dead,
                                             i==n.people.excluded,floor,stamp,serial,trace)
            check(part>=0,'native actor query')
            a.stamp = stamp.value
            if part:
                slot[0] = a.slot
                self.part = PARTS[part]
            self.actor_visits.append(i)
            ptr,sprite = handle(i),SPRITE+i*0x2000
            for pc in trace.entries[:trace.count]:
                if pc in (0x8a8b18,0x8a8d58):
                    addr = ptr+0x88
                elif pc in (0x88cb98,0x8a3f00):
                    addr = ptr
                else:
                    addr = sprite+(0x1148 if pc==0x8a5aa0 else 0)
                self.dispatch_c.append((pc,addr))
            return part
        except Exception as exc:
            self.errors.append(exc)
            return -1

    def compare(self,start,end,radius,*,floor=False,exclude=None,flags=0):
        part,hit = super().compare(start,end,radius,floor=floor,exclude=exclude,flags=flags)
        n = self.native
        n.people.excluded = -1 if exclude is None else exclude
        for a in n.actors:
            a.flags = flags
        self.visits.clear()
        self.dispatch_c.clear()
        self.actor_visits.clear()
        self.part = None
        try:
            result = n.world.sweep(start,end,radius,floor)
        finally:
            if self.errors:
                raise self.errors[0]
        check(self.visits==self.ee.route,'C room order')
        check(self.dispatch_c==self.dispatch,f'actor dispatch {self.dispatch_c} vs {self.dispatch}')
        check(n.scene.updates==self.ee.read(SCENE+0x544),'C and EE query serials')
        for i in self.transforms:
            check(n.actors[i].stamp==self.ee.read(handle(i)+0x80),'C and EE actor stamps')
        check(result.reply.hit==int(hit is not None),'C hit status')
        reply = None
        if hit:
            check((result.reply.fraction,tuple(result.reply.normal),result.kind)==hit[:3],
                  f'C world hit {result.reply.fraction} {tuple(result.reply.normal)} vs {hit}')
            owner = result.reply.actor
            check((handle(owner)&0xffffffff if owner>=0 else 0xffffffff)==self.ee.read(FILTER+4)
                  and result.slot==self.ee.read(FILTER+8),'C filter ownership')
            check((self.part if owner>=0 else None)==part,'C hit part')
            reply = hit[:3],owner,result.slot
        self.solids.append((tuple(start),tuple(end),radius,reply))
        self.results[part or ('terrain' if hit else 'miss')] += 1
        self.counts.update(casts=1,rooms=len(self.visits),actor_visits=len(self.actor_visits),
                           dispatch=len(self.dispatch_c),
                           repeated_visits=len(self.actor_visits)-len(set(self.actor_visits)))
        return part,hit

    def local(self,a,b,radius,limit=1.):
        native = self.room.init(a,b,radius)
        native.fraction,native.kind = limit,22
        self.ee.store(contact.PROBE+0x44,bits(limit))
        self.ee.store(contact.PROBE+0x48,22)
        status = self.ee.run(0x8a8408,contact.COLLIDE,contact.PROBE,SPRITE+0x1148)
        code = self.native.lib.eqoa_capsule_local(native,self.shape)
        expected = self.capsule.sweep(a,b,radius,limit)
        check(status==int(code>0)==int(expected is not None),'local result')
        self.room.verify(native,'native local capsule')
        if expected:
            check((native.fraction,tuple(native.normal),PARTS[code])==expected,'local Python hit')
        return PARTS[code]


def local_trials(scene):
    cases = [
        ((.5,1.,0.),(-2.,1.,0.),1.), ((.7,1.,0.),(2.,1.,0.),1.),
        ((.7,1.,0.),(0.,1.,0.),1.), ((2.,1.,1.),(-2.,1.,1.),1.),
        ((2.,1.,0.),(0.,1.,0.),.5), (ZERO,ZERO,1.),
        ((0.,4.,0.),ZERO,1.), ((0.,-2.,0.),ZERO,1.),
        ((0.,2.7,0.),(0.,1.,0.),0.), ((.7,1.,0.),(0.,1.,0.),0.)
    ]
    directed = [scene.local(a,b,.5,t) for a,b,t in cases]
    rng = random.Random(281)
    hits = Counter()
    for _ in range(800):
        a = tuple(rng.uniform(-2.,3.) for _ in range(3))
        b = tuple(rng.uniform(-2.,3.) for _ in range(3))
        hits[scene.local(a,b,rng.choice([.6,.125,.001]),rng.choice([0.,1.,1.,1.,.25,.75]))] += 1
    return dict(seed=281,counts=hits,directed=directed)


def transformed_trials(scene):
    rng = random.Random(70)
    hits = Counter()
    for angles,scale in [(ZERO,1.),((.3,.2,.1),1.15),((1.7,-.6,.4),.65),((.1,0.,0.),.8)]:
        scene.place((5434.,22.6875,5297.),angles,scale)
        for _ in range(20):
            def random_point():
                return add((5434.,23.7,5297.),tuple(rng.uniform(-2.,2.) for _ in range(3)))
            part,hit = scene.compare(random_point(),random_point(),rng.choice([.2,.4,.6]),exclude=1)
            hits[part or ('terrain' if hit else 'miss')] += 1
    return dict(seed=70,counts=hits)
