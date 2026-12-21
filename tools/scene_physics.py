"""Connect original VIWalkControl to solid and environment queries in one EE memory."""
import ctypes as ct
from dataclasses import dataclass
import math
import struct

from .actor_motion import CLOCK
from .collision_geometry import LAVA, object_at, parse, room206
from .contact import COLLIDE, Face, Probe, Vec
from .contact_environment import Env, pieces, query
from .contact_scene import SCENE, SIMPLE, SLOTS, POOL, trace_rooms
from .map_systems import Evidence, check
from .movement import vec, normalize, Movement, move
from .movement_step import State, process
from .portal import lava_rooms
from .pose_oracle import BASE, bits, real
from .static_actor import catalogue

WALK, CAST, SOURCE, DEST, FILTER = 0x1ed000,0x1ee000,0x1ee100,0x1ee110,0x1ee120
DATA = 0x60000
SOLID, RAY, TRANSITION, FLAGS = 0x8814f8,0x8815a8,0x881710,0x880668
MOVE, PROCESS, COPY = 0x8a2a78,0x8a10b8,0x8a49a0
RANGES = ((0x8a10b8,0x8a20a8),(0x8a2498,0x8a3f28),(0x8a48f8,0x8a4af8),
          (0x88cb20,0x88cba8),(0x83ca40,0x83cd68),(0x87e140,0x87e148),
          (0x816de8,0x816e90))


@dataclass
class Surface:
    slot: int
    key: int
    offset: int
    data: object
    faces: object


class PhysicsEE(Env):
    """No reply injection at Move, Collide, CollideRoom or GetEnvFlags."""
    def __init__(self):
        super().__init__()
        e = Evidence()
        self.words.update({p:e.read(p) for a,b in RANGES for p in range(a,b,4)})
        self.calls = []
        self.actor_slots = set()
        self.substeps = []
        self.observers = {SOLID:self.solid, RAY:self.ray, TRANSITION:self.transition,
                          FLAGS:self.flags_enter,0x8a11c0:self.step,0x8a2f0c:self.fit}
        self.run(0x8a4ad8)
        self.init_controller()

    def init_controller(self):
        self.run(0x8a3c10,WALK)
        self.run(0x8a3d88,WALK)

    def service(self,pc,r,f):
        if pc==0x126368:
            f[0] = bits(math.cos(real(f[12])))
        elif pc==0x1309bc and hasattr(self,'translation_copy'):
            dest,src,n = r[4:7]
            check((dest,src,n)==self.translation_copy,'live zone translations')
            self.mem[dest:dest+n] = self.mem[src:src+n]
            r[2] = dest
        elif pc==0x127328:
            f[0] = bits(math.pow(real(f[12]),real(f[13])))
        else:
            super().service(pc,r,f)

    def store(self,addr,value,n=4):
        if n==4 and addr in (0x8ff4f8,0x8ff4fc,0x8ff500,0x8ff508,0x8ff50c,0x8ff510):
            struct.pack_into('<I',self.image,addr-BASE,value&0xffffffff)
        else:
            super().store(addr,value,n)

    def xyz(self,p):
        return struct.unpack_from('<3f',self.mem,p)

    def state(self):
        def word(i):
            return self.read(WALK+i)
        return State(*(self.xyz(WALK+i) for i in range(0xb0,0xf8,12)),word(0xf8),
                     real(word(0xfc)),word(0x100),real(word(0x104)),self.xyz(WALK+0x10c),
                     real(word(0x108)))

    def setup(self,s):
        self.calls.clear()
        self.substeps.clear()
        self.store(WALK+0xa8,CLOCK,8)
        vectors = (s.position,s.angles,s.velocity,s.spin,s.acceleration,s.torque)
        for i,v in enumerate(vectors):
            struct.pack_into('<3f',self.mem,WALK+0xb0+i*12,*v)
        struct.pack_into('<IfI6f',self.mem,WALK+0xf8,s.flags,s.floor,s.locomotion,
                         s.offset,s.target,*s.normal,0.)
        self.run(COPY,WALK+0x130,WALK+0xa8)
        # Run and Walk can reuse cached axes before the first Process substep.
        self.run(0x8a3328,WALK)

    def step(self,r,f):
        self.substeps.append(self.state())

    def fit(self,r,f):
        self.fit_points = self.xyz(r[29]+0xe0),self.xyz(r[29]+0xf0)

    def at_return(self,r,callback):
        # Observe the instruction after JAL's delay slot, preserving guest execution.
        pc = r[31]
        check(pc in self.words and pc not in self.observers,'unexpected scene caller')
        def record(regs,floats):
            del self.observers[pc]
            callback(regs[2])
        self.observers[pc] = record

    def solid(self,r,f):
        self.observe_cast(r,True)

    def ray(self,r,f):
        self.observe_cast(r,False)

    def observe_cast(self,r,sphere):
        p,flt = r[5:7]
        self.route.clear()
        start,end = self.xyz(p),self.xyz(p+12)
        radius = real(self.read(p+0x58)) if sphere else 0.
        def result(status):
            check(status in (0,1),'invalid scene response')
            hit = None
            if status:
                actor,slot = self.read(flt+4),self.read(flt+8)
                check((actor==0xffffffff or (actor,slot) in self.actor_slots) and
                      self.read(flt+12)==0xffffffff,
                      'unexpected hit ownership')
                hit = (real(self.read(p+0x44)),self.xyz(p+0x4c),self.read(p+0x48),
                       slot)
                if actor!=0xffffffff:
                    hit += (actor,)
            self.calls.append(('solid',start,end,radius,self.route.copy(),hit))
        if r[31]:
            self.at_return(r,result)
        else:
            self.finish = result

    def flags_enter(self,r,f):
        p = self.xyz(r[5])
        self.at_return(r,lambda status:self.calls.append(('flags',p,status)))

    def transition(self,r,f):
        p = r[5]
        check(self.read(p+0x2c)==15 and self.read(p+0x3c)==0x907020,'transition settings')
        def result(status):
            self.calls.append(('environment',self.xyz(p),self.xyz(p+12),
                               bool(status),real(self.read(p+0x38)),self.read(p+0x30)))
        self.at_return(r,result)


class ScenePhysics:
    """Validate guest execution against a C mesh sweep and Python BSP/controller."""
    def __init__(self,lib,rooms):
        self.lib = lib
        self.scene = SCENE
        self.ee = m = PhysicsEE()
        self.surfaces = {}
        self.expected = []
        self.triangles = []
        self.resident = set()
        data = LAVA.read_bytes()
        directory = catalogue(data)[0]
        table = lava_rooms()
        cursor = DATA
        check(max(m.rooms.values())+120<=cursor,'collision memory layout')
        m.store(m.rooms[0,206]+0x1c,-1)
        for i,room in enumerate(sorted(set(rooms))):
            key = table[room].sprite
            if not key:
                continue
            off,size = directory[key]
            end = off+size
            pos = object_at(data,object_at(data,off+12)[3])[3]
            check(object_at(data,off)[0]==0x2310 and object_at(data,pos)[3]==end,
                  'room collision extent')
            g = parse(data,pos,room206().translations)
            check(i<20 and cursor+0x100+len(g.arrays)<WALK,'resident mesh capacity')
            m.store(SLOTS+i*12,cursor)
            m.store(cursor+0x3c,SIMPLE)
            m.store(cursor+0x44,i)
            m.store(POOL+i*12,cursor+0x80)
            g.install(m,cursor+0x80,cursor+0x100,COLLIDE)
            cursor = (cursor+0x10f+len(g.arrays))&~15
            faces = (Face*len(g.triangles))(*(Face(*t[:4]) for t in g.triangles))
            self.surfaces[room] = Surface(i,key,pos,g,faces)
        self.load(self.surfaces)

    def load(self,rooms):
        self.resident = set(rooms)
        check(self.resident<=self.surfaces.keys(),'unknown room')
        for j,surface in self.surfaces.items():
            self.ee.store(self.ee.rooms[0,j]+0x1c,surface.slot if j in self.resident else -1)

    def flags(self,p):
        leaf, = pieces(self.ee.world,p,p)
        self.expected.append(('flags',p,leaf[3]))
        return leaf[3]

    def transition(self,start,end):
        result = query(self.ee.world,start,end,15,True)
        self.expected.append(('environment',start,end,*result))
        if result[0]:
            return result[1]

    def sweep(self,start,end,radius):
        start,end,radius = vec(start),vec(end),real(bits(radius))
        p = Probe()
        self.lib.eqoa_probe_init(p,Vec(*start),Vec(*end),radius)
        winning = None

        def intersect(zone,room,best):
            nonlocal winning
            if zone!=0 or room not in self.resident:
                return None
            s = self.surfaces[room]
            index = ct.c_size_t()
            if self.lib.eqoa_probe_mesh(p,s.faces,len(s.faces),index):
                t = s.data.triangles[index.value]
                winning = room,index.value,t.strip,t.index
                return p

        route,best = trace_rooms(self.ee.world,start,end,radius,intersect)
        hit = None
        if best is not None:
            normal = normalize(tuple(x+0. for x in p.normal))
            hit = p.fraction,normal,p.kind&0xffffffff,self.surfaces[winning[0]].slot
        self.triangles.append(winning)
        self.expected.append(('solid',start,end,radius,route,hit))
        return hit[:2] if hit else None

    def reset(self):
        self.expected.clear()
        self.triangles.clear()
        self.ee.calls.clear()

    def match(self):
        m = self.ee
        check(len(self.expected)==len(m.calls),f'query counts {len(self.expected)}, {len(m.calls)}')
        for i,(a,b) in enumerate(zip(self.expected,m.calls)):
            check(a==b,f'query {i} predicted {a}, observed {b}')

    def cast(self,start,end,radius):
        self.reset()
        result = self.sweep(start,end,radius)
        m = self.ee
        struct.pack_into('<3f',m.mem,SOURCE,*start)
        struct.pack_into('<3f',m.mem,DEST,*end)
        m.run(0x83ce88 if radius else 0x83c7a8,CAST,SOURCE,DEST,f12=radius)
        m.store(FILTER,-1)
        status = m.run(SOLID if radius else RAY,self.scene,CAST,FILTER,step_limit=5000000)
        m.finish(status)
        self.match()
        return result

    def move(self,start,target,flags,remote=False,velocity=(0.,0.,0.),acceleration=(0.,0.,0.)):
        self.reset()
        m = self.ee
        m.setup(State(position=start,flags=flags,floor=start[1],velocity=velocity,
                      acceleration=acceleration))
        struct.pack_into('<3f',m.mem,WALK+0xb0,*target)
        rc = m.run(MOVE,WALK,int(remote),self.scene,step_limit=6000000)
        check(rc==0,'Move status')
        result = move(start,target,self.sweep,remote=remote,flags=flags,velocity=velocity,
                      acceleration=acceleration,samples=self.flags,env_fraction=self.transition)
        self.match()
        s = m.state()
        actual = Movement(s.position,s.velocity,s.acceleration,s.flags,s.floor,s.normal,s.offset,
                          *m.fit_points)
        check(actual==result,f'Move {actual} vs {result}')
        return result

    def frame(self,s,ms,cmd=None,remote=False,*,resume=False):
        self.reset()
        m = self.ee
        if resume:
            check(m.state()==s,'controller changed between frames')
            m.substeps.clear()
        else:
            m.setup(s)
        stamp = m.read(WALK+0x130,8)
        m.store(self.scene+0x480,stamp+ms,8)
        if cmd:
            m.run(0x8a1450 if cmd.run else 0x8a1280,WALK,f12=cmd.forward,f13=cmd.side)
            m.run(0x8a1d68,WALK,f12=cmd.turn)
            m.run(0x8a1e50,WALK,f12=cmd.pitch)
        check(m.run(PROCESS,WALK,int(remote),self.scene,step_limit=12000000)==0,'Process status')
        check(m.read(WALK+0x130,8)==stamp+max(ms,0),'Process clock')
        result,landing,history = process(s,ms,self.sweep,remote=remote,cmd=cmd,
                                         samples=self.flags,env_fraction=self.transition)
        self.match()
        check(history==m.substeps,'substep state mismatch')
        check(m.read(WALK+0x118)==landing and m.state()==result,'frame result')
        return result
