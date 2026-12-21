"""Direct EE and C11 comparison at the LAVASTM x=6000 world plane."""
from dataclasses import asdict
from hashlib import sha256
import math
from pathlib import Path
import struct
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.collision_geometry import object_at, parse, translations_at
from tools.contact_scene import (COLLIDE, SCENE, SPRITE, SIMPLE, SLOTS, POOL, ZONES,
                                 TRANSLATIONS)
from tools.map_systems import Evidence, check
from tools.movement_step import Input, State
from tools.portal import read_table
from tools.process_native import Controller, Frame, Command
from tools.room_trace import LAVA, DIGEST
from tools.scene_physics import (PhysicsEE, CAST, FILTER, SOURCE, DEST, SOLID, RAY,
                                 WALK, PROCESS, CLOCK)
from tools.scene_physics_audit import save
from tools.world_query import World, Visit, Observe, library

PAIR = (140,376)


class BorderEE(PhysicsEE):
    """Two distinct translation tables, one per zone in the world."""
    def __init__(self):
        super().__init__()
        self.store(self.rooms[0,206]+0x1c,-1)
        self.copies = []
        self.tables = {}

    def service(self,pc,r,f):
        if pc!=0x1309bc:
            return super().service(pc,r,f)
        d,s,n = r[4:7]
        check((d,n)==(COLLIDE+0x90,72) and s in self.tables,'zone table service')
        self.copies.append(self.tables[s])
        self.mem[d:d+n] = self.mem[s:s+n]
        r[2] = d

    def install(self,z,mesh):
        sprite = SPRITE+0x80*z
        buffer = 0x90000+0x2000*z
        trans = TRANSLATIONS+0x100*z
        check(max(self.rooms.values())+120<=buffer and len(mesh.arrays)<0x1f00,'test storage')
        self.store(SLOTS+z*12,sprite)
        self.store(sprite+0x3c,SIMPLE)
        self.store(sprite+0x44,z)
        self.store(POOL+12*z,buffer)
        mesh.install(self,buffer,buffer+0x100,COLLIDE)
        check(len(mesh.translations)==6,'zone translations')
        self.store(ZONES+z*0x250+0x54,6)
        self.store(ZONES+z*0x250+0x58,trans)
        self.tables[trans] = z
        for i,shift in enumerate(mesh.translations):
            struct.pack_into('<3f',self.mem,trans+12*i,*shift)

    def cast(self,start,end,radius):
        struct.pack_into('<3f',self.mem,SOURCE,*start)
        struct.pack_into('<3f',self.mem,DEST,*end)
        self.run(0x83ce88 if radius else 0x83c7a8,CAST,SOURCE,DEST,f12=radius)
        self.store(FILTER,-1)
        status = self.run(SOLID if radius else RAY,SCENE,CAST,FILTER,step_limit=500000)
        self.finish(status)


class Seam:
    def __init__(self,lib):
        data = LAVA.read_bytes()
        check(sha256(data).hexdigest()==DIGEST,'LAVASTM revision')
        self.lib = lib
        self.ee = BorderEE()
        self.c = World(lib,self.ee.world)
        self.calls = []
        self.route = []
        self.triangles = []
        self.c.query.visit = Visit(self.visit)
        self.c.query.observe = Observe(self.observe)
        self.geometry = []
        for z,room in enumerate(PAIR):
            zone = self.ee.world.zones[z]
            shifts = translations_at(data,object_at(data,zone.tree.offset)[3])
            key = read_table(data,zone.room_table)[room].sprite
            directory = object_at(data,zone.room_table)[3]
            tag,_,_,stop = object_at(data,directory)
            check(tag==0x9000,'zone resource table')
            entries = struct.iter_unpack('<QII',data[directory+16:stop])
            (off,size), = [(p,n) for p,n,k in entries if k==key]
            pos = object_at(data,object_at(data,off+12)[3])[3]
            check(object_at(data,off)[0]==0x2310 and object_at(data,pos)[3]==off+size,'mesh span')
            g = parse(data,pos,shifts)
            self.ee.install(z,g)
            self.c.bind(z,room,z,g)
            self.geometry.append(dict(zone=z,room=room,key=key,offset=pos,triangles=len(g.triangles),
                                      sha256=sha256(g.arrays).hexdigest(),translations=shifts))

    def load(self,slots):
        for z,room in enumerate(PAIR):
            slot = z if z in slots else -1
            self.c.zones[z].rooms[room].slot = slot
            self.ee.store(self.ee.rooms[z,room]+0x1c,slot)

    def visit(self,_,zone,room):
        self.route.append((zone,room))

    def solid(self,a,b,r,h):
        hit = None
        if h.reply.hit:
            hit = (h.reply.fraction,tuple(h.reply.normal),h.kind&0xffffffff,h.slot)
        self.triangles.append((h.zone,h.room,h.triangle) if hit else None)
        self.calls.append(('solid',a,b,r,self.route.copy(),hit))
        self.route.clear()

    def observe(self,_,kind,a,b,r,h):
        if kind==4:
            self.calls.append(('flags',tuple(a.contents),h.contents.reply.mask))
        elif kind==3:
            self.calls.append(('environment',tuple(a.contents),tuple(b.contents),
                               bool(h.contents.reply.hit),h.contents.reply.fraction,
                               h.contents.reply.mask))
        else:
            self.solid(tuple(a.contents),tuple(b.contents),r,h.contents)

    def match(self):
        m = self.ee
        check(len(self.calls)==len(m.calls),'query count')
        for actual,guest in zip(self.calls,m.calls):
            check(actual==guest,f'query mismatch {actual} vs {guest}')
        # Each projection here visits at most one room per zone.
        zones = [z for event in self.calls if event[0]=='solid' for z,i in event[4]]
        check(zones==m.copies,'zone translation order')
        check((self.c.scene.stamp,self.c.scene.updates+11)==
              (m.read(SCENE+0x48),m.read(SCENE+0x544)),'visit counters')
        self.calls.clear()
        m.copies.clear()
        m.calls.clear()
        info = self.triangles.copy()
        self.triangles.clear()
        return info

    def cast(self,x0,x1,radius):
        a,b = (x0,65.,5300.),(x1,40.,5300.)
        self.ee.cast(a,b,radius)
        hit = self.c.sweep(a,b,radius)
        self.solid(a,b,radius,hit)
        record, = self.ee.calls
        triangle, = self.match()
        return dict(x=[x0,x1],radius=radius,rooms=record[4],hit=record[5],triangle=triangle)

    def run(self,direction,evict):
        m = self.ee
        state = State(position=(6000.-2*direction,54.126,5300.),floor=54.126,
                      flags=1,angles=(math.pi/2*direction,0,0))
        m.setup(state)
        ctl = Controller.start(state)
        cmd = Input(forward=1.,run=True)
        rows = []
        for i in range(4):
            slots = [0] if evict and i>=2 else [0,1]
            self.load(slots)
            m.substeps.clear()
            m.store(SCENE+0x480,CLOCK+200*(i+1),8)
            m.run(0x8a1450,WALK,f12=1.,f13=0.)
            m.run(0x8a1d68,WALK,f12=0.)
            m.run(0x8a1e50,WALK,f12=0.)
            check(m.run(PROCESS,WALK,0,SCENE,step_limit=3000000)==0,'linked Process')
            rec = Frame()
            check(self.lib.eqoa_walk_process(ctl,Command(**asdict(cmd)),200,0,self.c.service,
                                              self.c.context,rec),'C Process')
            check(ctl.state()==m.state() and rec.landing==m.read(WALK+0x118),'frame result')
            check(m.read(WALK+0x130,8)==CLOCK+200*(i+1),'clock')
            check([rec.steps[j].state() for j in range(rec.count)]==m.substeps,'substep result')
            count = len(m.calls)
            copies = len(m.copies)
            winners = [tri for tri in self.match() if tri]
            rows.append(dict(resident_zones=slots,steps=rec.count,queries=count,
                             translations=copies,hits=winners,landing=rec.landing,
                             state=asdict(ctl.state())))
        return dict(start=asdict(state),input=asdict(cmd),ms=200,frames=rows)


def audit():
    with library() as lib:
        s = Seam(lib)
        probes = []
        for slots in ([],[0],[1],[0,1]):
            s.load(slots)
            cases = []
            for radius in (0.,.5):
                margin = radius+.03125
                for a,b in ((5999.,6001.),(6001.,5999.),(6000.,6000.),
                            (6000.-margin,6000.-margin),(6000.+margin,6000.+margin)):
                    cases.append(s.cast(a,b,radius))
            probes.append(dict(resident_zones=slots,casts=cases))
        east = s.run(1,False)
        west = s.run(-1,False)
        missing = s.run(1,True)
        return dict(archive=DIGEST,linked=Evidence().hashes['linked.elf'],
                    scope='Two room handles supplied. Separate EE and C scene state, zone 0 and 1.',
                    geometry=s.geometry,probes=probes,east=east,west=west,missing=missing,
                    instructions=s.ee.steps,distinct_pcs=len(s.ee.visited))


if __name__=='__main__':
    result = audit()
    save('world_query_seam',result)
    print(result['instructions'],'EE instructions',result['distinct_pcs'],'distinct PCs')
