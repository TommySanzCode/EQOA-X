"""Compare a live linked loader/actor scene to independent C lists and queries."""
import ctypes as ct
import struct
from collections import Counter

from . import scene_compare as sc, world_query as wq
from .character_contact import DiscSprite
from .combined_ee import ACTORS, SCENE, REFS, LOADER, CombinedEE
from .contact import Face, Vec
from .contact_scene import TRANSLATIONS
from .contact_actor import FILTER_VT, FLOOR_VT
from .map_systems import Evidence, check
from .movement_step import State, Input
from .native_capsule import Character
from .pose_oracle import real
from .process_native import Frame, Controller, Command
from .scene_physics import PhysicsEE, WALK, CAST, SOURCE, DEST, FILTER, SOLID, RAY, PROCESS
from .static_contact import COLLIDE

ROOMS = (206,204)
NONE = 0xffffffff
CAPACITY = 48


class Entry(ct.Structure):
    _fields_ = [('actor',Character),('character',sc.I),('faces',ct.POINTER(Face)),
                ('count',ct.c_size_t),('triangle',ct.c_size_t)]


class Contacts(ct.Structure):
    _fields_ = [('entries',ct.POINTER(Entry)),('count',sc.U),('excluded',sc.I)]


def handle(i):
    return ACTORS+0x200*i


def index(a):
    i,offset = divmod(a-ACTORS,0x200)
    check(offset==0 and 0<=i<CAPACITY,'actor handle')
    return i


class Scene:
    loader_class = CombinedEE
    physics_class = PhysicsEE

    def __init__(self,lib):
        self.lib = lib
        lib.eqoa_scene_update_bounds.argtypes = [sc.P(sc.State),sc.U,sc.P(sc.F),sc.P(sc.F)]
        lib.eqoa_scene_update_bounds.restype = sc.I
        e = Evidence()
        self.ee = m = self.loader_class(e)
        self.initial = m.allocs.copy()
        self.source = m.character_source(DiscSprite(e))
        self.host = s = sc.state(lib,m.world,count=CAPACITY)
        s.updates = 1
        self.world = world = wq.World(lib,m.world,s)
        self.entries = (Entry*CAPACITY)()
        self.contacts = Contacts(self.entries,CAPACITY,-1)
        world.query.user = ct.cast(ct.pointer(self.contacts),ct.c_void_p)
        world.query.actor = wq.Actor(('eqoa_actor_query',lib))
        self.routes,self.observed = [],[]
        world.query.visit = wq.Visit(lambda _,z,r:self.routes.append((z,r)))
        world.query.observe = wq.Observe(self.observe)
        self.bound = {}
        self.active = {}
        self.names = {}
        self.seen = set()
        self.resident = {}
        self.shapes = {}
        self.p = p = self.physics_class()
        p.mem = m.mem
        p.words.update(m.words)
        p.rooms,p.tracking = m.rooms,m.tracking
        p.translation_copy = COLLIDE+0x90,TRANSLATIONS,72
        p.init_controller()
        self.limits = []
        p.observers[SOLID] = self.probe
        self.skipped = []
        p.observers[0x8a114c] = self.skip_time
        p.observers[0x8a11c0] = self.commit
        self.counts = Counter()

    def skip_time(self,r,f):
        self.skipped.append(r[17])
        self.clock_only = True

    def commit(self,r,f):
        if self.clock_only:
            self.clock_only = False
        else:
            self.p.step(r,f)

    def probe(self,r,f):
        # Observe the fraction *before* Collide, including failed slide retries.
        self.limits.append((r[31],real(self.p.read(r[5]+0x44))))
        self.p.solid(r,f)

    def update(self,i,position,hpr,scale,bounds=None,sphere=None):
        a = self.host.actors[i]
        a.location[:],a.hpr[:],a.scale = position,hpr,scale
        if bounds is None:
            # Constructor 00832058..70 zeroes the outer sphere even on slot reuse.
            a.sphere[:] = (0.,)*4
            ptr = handle(i)
            check(bytes(a.sphere)==self.ee.mem[ptr+0x88:ptr+0x98],'proxy sphere')
            check(self.lib.eqoa_scene_proxy(self.host,i)==0,'proxy placement')
            return
        check(self.lib.eqoa_scene_update_bounds(self.host,i,(sc.F*6)(*bounds),sphere)==0,
              'actor placement')
        ptr = handle(i)
        check(bytes(a.matrix)==self.ee.mem[ptr:ptr+64],'transform')
        check(bytes(a.sphere)==self.ee.mem[ptr+0x88:ptr+0x98],f'actor {i} outer sphere')

    def place(self,name,position,hpr=(0.,0.,0.),scale=1.):
        m = self.ee
        if name in self.names:
            i = self.names[name]
            m.place(position,hpr,scale,actor=handle(i))
        else:
            i = index(m.place(position,hpr,scale,source=self.source))
            self.names[name] = i
            entry = self.entries[i]
            entry.character = 1
            entry.actor.shape = self.lib.eqoa_capsule_default()
            slot = entry.actor.slot = m.read(handle(i)+0x60)
            ptr = m.sprite(slot)
            check(bytes(entry.actor.shape)==m.mem[ptr+0x1148:ptr+0x1168],'copied capsule')
        self.update(i,position,hpr,scale,sc.character_box())
        self.verify_lists()
        return i

    def release(self,name):
        i = self.names.pop(name)
        order = self.ee.handles()+[0x7fffffff]
        check(self.ee.release(handle(i))==order[order.index(handle(i))+1],'character release')
        self.remove(i)
        self.verify_lists()

    def remove(self,i):
        check(self.lib.eqoa_scene_remove(self.host,i)==0,'remove')
        self.entries[i] = Entry()
        self.bound.pop(i,None)
        self.active.pop(i,None)

    def verify_lists(self):
        m,s = self.ee,self.host
        check((s.stamp,s.updates)==(m.read(SCENE+0x48),m.read(SCENE+0x544)),
              f'stamps C {(s.stamp,s.updates)} EE {(m.read(SCENE+0x48),m.read(SCENE+0x544))}')
        links = m.records()
        check(sc.chain(s,s.all)==links,'global list order')
        check(set(self.names.values())|set(self.active)==set(map(index,m.handles())),'actor set')
        check(m.read(m.sprite(self.source)+4)==m.read(m.read(REFS)+4)==1+len(self.names),
              'character source and map counts')
        self.p.actor_slots.clear()
        for ptr in m.allocated:
            i = index(ptr)
            check(m.chain(ptr+0x98,8)==sc.chain(s,s.actors[i].rooms,'_room'),'actor room order')
            self.p.actor_slots.add((ptr,m.read(ptr+0x60)))
        current = {(z,r) for z,r,_ in links}
        for z,r in current|self.seen:
            check(m.chain(m.rooms[z,r]+0x68,16)==sc.chain(s,s.zones[z].rooms[r].actors,'_actor'),
                  'room actor order')
        self.seen = current
        self.counts['lists'] += 1

    def attach(self,i,j,n,slot):
        m = self.ee
        rec = m.statics[j][n]
        source = m.read(m.sprite(slot)+0x38)
        if source==NONE:
            source = slot
        key = rec.key
        check(m.read(m.sprite(source))==key,'static resource key')
        if (key,m.sprite(source)) not in self.shapes:
            off = m.directory[key][0]
            m.validate_resource(source,off)
            self.shapes[key,m.sprite(source)] = m.meshes[source]
        faces = self.shapes[key,m.sprite(source)]
        entry = self.entries[i]
        if faces:
            entry.faces,entry.count = faces,len(faces)
        entry.actor.slot,entry.actor.flags = slot,8
        self.bound[i] = source
        off = m.directory[key][0]
        box = off+(16 if m.types[key]==0x2e00 else 28)
        sphere = None
        if m.types[key]==0xc100:
            # 008580ec sets radius 1 separately from the box in the no-raster path.
            bounds = (-1.,)*3+(1.,)*3
            sphere = (sc.F*4)(0,0,0,1)
        else:
            bounds = struct.unpack_from('<6f',m.data,box)
        self.update(i,rec.placement[:3],rec.placement[3:6],rec.placement[6],bounds,sphere)

    def sync(self,j):
        m = self.ee
        addr = m.rooms[0,j]
        flags,slot = m.read(addr),m.read(addr+0x1c)
        if slot==NONE:
            self.resident.pop(j,None)
            self.world.zones[0].rooms[j].slot = -1
        elif j not in self.resident:
            key = m.headers[j].sprite
            ptr = m.sprite(slot)
            check(m.read(ptr)==key,'terrain key')
            m.validate_resource(slot,m.directory[key][0])
            self.world.bind(0,j,slot,m.geometry[ptr])
            self.resident[j] = slot
        count,table = m.read(addr+0x3c),m.read(addr+0x40)
        if not count:
            return []
        check(count==len(m.statics[j]),'room actor count')
        enabled = flags&0x38==0x38
        added = []
        for n,rec in enumerate(m.statics[j]):
            p = m.read(table+n*4)
            i = index(p)
            check(p in m.allocated and m.read(p+0x64)==rec.key and
                  m.mem[p+0x44:p+0x60]==struct.pack('<7f',*rec.placement),'actor record')
            if i not in self.active:
                self.active[i] = (j,n)
                self.entries[i].actor.flags = 12
                self.entries[i].actor.slot = -1
                self.update(i,rec.placement[:3],rec.placement[3:6],rec.placement[6])
            check(self.active[i]==(j,n),'actor reused before release')
            check(m.read(p+0x40)==(8 if enabled else 12),'actor enablement')
            if enabled and i not in self.bound:
                self.attach(i,j,n,m.read(p+0x60))
                added.append(p)
        return added

    def tick(self,x,available=True,y=48.):
        m = self.ee
        events = m.tick(x,available,y)
        self.host.stamp += 1
        self.host.updates += 1
        for action,*args in events:
            if action=='destroy':
                self.remove(index(args[0]))
        new = [p for j in ROOMS for p in self.sync(j)]
        check([row for row in events if row[0] in ('flush','update')]==
              [('flush',len(new))]+[('update',p) for p in new],'update queue')
        self.verify_lists()
        return events

    def drain(self):
        # Controlled shutdown. Outer radii still drive real evictions. Prevent
        # new room requests at the destination outside both tested rooms.
        self.ee.store(SCENE+0x2a60,0)
        self.ee.store(SCENE+0x2a68,0)
        self.tick(5471.5,y=126.)

    def finish(self):
        m = self.ee
        check(not self.active and not self.resident and not self.names,'scene still in use')
        check(m.run(0x87fc18,SCENE,self.source)==0,'release character source')
        check(m.allocs==self.initial and not m.live and not m.allocated,'leaked allocation')
        check(all(m.read(a)==0 for a in (SCENE+0x3e4,SCENE+0x414,SCENE+0x42c,
                                          COLLIDE+0x210,LOADER+0x684)),'live slots')

    def observe(self,_,kind,a,b,r,result):
        reply = result.contents.reply
        if kind==4:
            self.observed.append(('flags',tuple(a.contents),reply.mask))
        elif kind==3:
            self.observed.append(('environment',tuple(a.contents),tuple(b.contents),
                                  bool(reply.hit),reply.fraction,reply.mask))
        else:
            self.hit(a.contents,b.contents,r,result.contents)

    def hit(self,a,b,r,h):
        answer = None
        if h.reply.hit:
            answer = h.reply.fraction,tuple(h.reply.normal),h.kind&NONE,h.slot
            if h.reply.actor!=-1:
                answer += (handle(h.reply.actor),)
        self.observed.append(('solid',tuple(a),tuple(b),r,self.routes.copy(),answer))
        self.routes.clear()

    def compare(self):
        check(len(self.p.calls)==len(self.observed),'wrong number of queries')
        for a,b in zip(self.p.calls,self.observed):
            check(a==b,f'linked {a} vs host {b}')
            self.counts[a[0]] += 1
        self.p.calls.clear()
        self.observed.clear()
        for ptr in self.ee.allocated:
            i = index(ptr)
            check(self.entries[i].actor.stamp==self.ee.read(ptr+0x80),
                  f'actor {i} stamp {self.entries[i].actor.stamp} vs {self.ee.read(ptr+0x80)}')

    def cast(self,a,b,radius,exclude=None,floor=False):
        p = self.p
        self.contacts.excluded = self.names[exclude] if exclude else -1
        struct.pack_into('<3f',p.mem,SOURCE,*a)
        struct.pack_into('<3f',p.mem,DEST,*b)
        p.run(0x83ce88 if radius else 0x83c7a8,CAST,SOURCE,DEST,f12=radius)
        p.store(FILTER,handle(self.contacts.excluded) if exclude else -1)
        p.store(FILTER+16,FLOOR_VT if floor else FILTER_VT)
        status = p.run(SOLID if radius else RAY,SCENE,CAST,FILTER,step_limit=6000000)
        p.finish(status)
        h = self.world.sweep(a,b,radius,floor)
        self.hit(Vec(*a),Vec(*b),sc.F(radius).value,h)
        self.compare()
        return h

    def start(self,name,initial):
        self.runner = name
        self.control = Controller.start(initial)
        self.p.setup(initial)
        self.p.store(WALK+0x64,handle(self.names[name]))

    def frame(self,ms,command):
        """Advance both controllers, then commit the runner with SetActorTransform."""
        p,c = self.p,self.control
        p.substeps.clear()
        self.limits.clear()
        self.skipped.clear()
        self.clock_only = False
        clock = p.read(WALK+0x130,8)+ms
        p.store(SCENE+0x480,clock,8)
        p.run(0x8a1450 if command.run else 0x8a1280,WALK,f12=command.forward,f13=command.side)
        p.run(0x8a1d68,WALK,f12=command.turn)
        p.run(0x8a1e50,WALK,f12=command.pitch)
        check(p.run(PROCESS,WALK,0,SCENE,step_limit=12000000)==0,'linked Process')
        check(self.skipped==([ms-200] if ms>200 else []) and p.read(WALK+0x130,8)==clock,
              'Process clock')
        rec = Frame()
        self.contacts.excluded = self.names[self.runner]
        cmd = Command(command.forward,command.side,command.turn,command.pitch,command.run)
        check(self.lib.eqoa_walk_process(c,cmd,ms,0,self.world.service,self.world.context,rec),
              'C Process')
        events = p.calls.copy()
        self.compare()
        check(rec.landing==p.read(WALK+0x118) and c.state()==p.state(),'controller result')
        check([rec.steps[j].state() for j in range(rec.count)]==p.substeps,'controller substeps')
        self.counts['substeps'] += rec.count
        self.place(self.runner,c.state().position,c.state().angles)
        return c.state(),rec.landing,events
