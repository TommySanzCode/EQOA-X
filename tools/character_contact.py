"""New reconstruction of the default VICSprite capsule and a moving scene fixture."""
from dataclasses import dataclass
import math
import os
import struct
from tempfile import TemporaryDirectory

from tools import contact, scene_compare
from tools.actor_motion import ZERO, add, difference, f, scaled
from tools.character_playback import build, fixtures, Playback
from tools.collision_geometry import room206
from tools.contact import Hit
from tools.contact_actor import FILTER_VT, FLOOR_VT
from tools.contact_scene import SceneSweep, FILTER, SLOTS, trace_rooms
from tools.ee_render import inverse_affine, matrix, normalized, transform
from tools.map_systems import Evidence, check
from tools.movement import UP, WALK, PROBE, cross, dot, length, normalize, point, reject, vec
from tools.movement_step import StepWalk
from tools.pose_oracle import PoseEE
from tools.scene_disc import character_box
from tools.scene_oracle import actor


@dataclass(frozen=True)
class Capsule:
    """The eight values written by SetDefaults at 00841400..00841474."""
    origin: tuple = ZERO
    axis: tuple = UP
    height: float = 2.
    radius: float = .5

    @property
    def top(self):
        return add(self.origin, scaled(self.axis, self.height))

    def depth(self, p):
        return f(dot(p,self.axis)-dot(self.origin,self.axis))

    def inside(self, p, radius, caps):
        # VICapsule::PointInSolid and VICylinder::PointInSolid.
        d = difference(p, self.origin)
        radial = reject(d,self.axis)
        r2 = f(radius*radius)
        if dot(radial,radial) > r2:
            return False
        if 0 <= self.depth(p) <= self.height:
            return True
        if not caps:
            return False
        upper = difference(self.top,p)
        return dot(d,d) <= r2 or dot(upper,upper) <= r2

    def sweep(self, a, b, radius, best=1.):
        """008a8408 and its ray helpers. Return the local normal and part struck."""
        a, b = vec(a), vec(b)
        r = f(self.radius+f(radius))
        delta = difference(b,a)
        size = length(delta)
        if not size:
            return None
        inv = f(1./size)
        direction = scaled(delta,inv)
        result = None

        def endcap(center, label):
            nonlocal best, result
            d = difference(a,center)
            axial = dot(d,direction)
            disc = f(f(axial*axial)-f(dot(d,d)-f(r*r)))
            if axial >= 0 or disc <= 0:
                return
            dist = -f(axial+f(math.sqrt(disc)))
            t = f(dist*inv)
            if t >= best:
                return
            if t > 0:
                p = add(a,scaled(direction,dist))
                normal = scaled(difference(p,center),f(1./r))
            else:
                t, normal = 0., normalize(d)
            best, result = t, (t,normal,label)

        def side():
            nonlocal best, result
            perpendicular = cross(direction,self.axis)
            mag = length(perpendicular)
            if not mag:
                return
            rec = f(1./mag)
            unit = scaled(perpendicular,rec)
            offset = f(dot(a,unit)-dot(self.origin,unit))
            if not -r < offset < r:
                return
            mid = f(-dot(cross(difference(a,self.origin),self.axis),unit)*rec)
            if mid <= 0:
                return
            chord = f(math.sqrt(f(f(r*r)-f(offset*offset))))
            projected = dot(direction,cross(unit,self.axis))
            dist = f(mid+f(chord/projected))
            t = f(max(0.,dist)*inv)
            if t >= best:
                return
            p = point(a,b,t)
            if 0 <= self.depth(p) <= self.height:
                normal = normalize(reject(difference(p,self.origin),self.axis))
                best, result = t, (t,normal,'side')

        if not self.inside(a,r,True):
            side()
            endcap(self.origin,'base')
            endcap(self.top,'top')
        elif not self.inside(a,self.radius,False):
            if self.inside(a,r,False):
                side()
            elif self.depth(a) < 0:
                endcap(self.origin,'base')
            else:
                endcap(self.top,'top')
        return result


RESOURCE = 0x6aeb9
TYPE = 5
VTABLE = 0x906d78
REBASE = 0x100000
SPRITE = 0x110000


def handle(index):
    return REBASE+actor(index) if index is not None else -1


def culled(a,b,radius,bound,best):
    """008a8b18 sphere or 008a8d58 ray against an actor's outer sphere."""
    delta = difference(b,a)
    d = difference(a,bound[:3])
    combined = f(radius+bound[3])
    gap = f(dot(d,d)-f(combined*combined))
    if gap <= 0.:
        return False
    size = length(delta)
    if size == 0.:
        return True
    inv = f(1./size)
    axial = dot(d,scaled(delta,inv))
    disc = f(f(axial*axial)-gap)
    return axial >= 0 or disc <= 0 or f(-f(axial+f(math.sqrt(disc)))*inv) >= best


class DiscSprite:
    """Project the disc fixture using the same playlist and maps as the playback oracle."""
    def __init__(self,e):
        from tests.test_playback import project, S, SCENE
        self.ptr, self.scene = S, SCENE
        self.ee = ee = PoseEE()
        with TemporaryDirectory() as d:
            lib = build(d)
            try:
                archive = fixtures(lib,{RESOURCE})
                try:
                    player = Playback(lib,next(archive))
                finally:
                    archive.close()
                self.key = player.character.key
                check(self.key == 3694867533 and player.character.skeleton == 1, 'disc character')
                project(ee, player)
            finally:
                if os.name == 'nt':
                    import _ctypes
                    _ctypes.FreeLibrary(lib._handle)
        ee.words.update({pc:e.read(pc) for pc in range(0x83d888,0x83de58,4)})
        check(ee.read(S+0x78) == 2 and ee.read(S+0x34) == TYPE, 'character setup')
        check(struct.unpack_from('<8f',ee.mem,S+0x1148) == (*ZERO,*UP,2.,.5), 'capsule defaults')
        check(e.read(0x83d254)==0x3c020090 and e.read(0x83d260)==0x24426d78 and
              e.read(0x83d268)==0xae42003c, 'character vtable assignment')
        ee.store(S+0x3c,VTABLE)
        struct.pack_into('<6f',ee.mem,S+8,*character_box())

    def set_death(self,dead):
        rc = self.ee.run(0x83d888,self.ptr,int(dead),0,self.scene)
        check(rc==0 and self.ee.read(self.ptr+0x1168)==int(dead), 'SetDeath')

    def install(self,ee,index):
        # Only the sprite prefix and capsule + death word are read by collision.
        ptr = SPRITE+index*0x2000
        for a,b in ((0,0x40),(0x1148,0x116c)):
            ee.mem[ptr+a:ptr+b] = self.ee.mem[self.ptr+a:self.ptr+b]
        ee.store(SLOTS+12*(index+1),ptr)


class CharacterScene:
    """Room 206 with up to two type-5 actors. Independent placement and hit calculations."""
    def __init__(self,lib,placement_lib):
        e = Evidence()
        geo = room206()
        self.ee = ee = SceneSweep(geo,e)
        self.room = contact.Comparison(lib,geo,ee)
        self.placement = scene_compare.Comparison(placement_lib,e,ee.world,count=2)
        self.disc = DiscSprite(e)
        for index in range(2):
            self.disc.install(ee,index)
        self.dead = False
        self.rooms = {}
        self.transforms = {}
        self.capsule = Capsule()
        for lo,hi in ((0x8407e0,0x840820),(0x80c160,0x80c4f0),(0x8a8e80,0x8a9560),
                      (0x88cb98,0x88cba8),(0x8a3f00,0x8a3f28),(0x882ae0,0x882b00)):
            ee.words.update({pc:e.read(pc) for pc in range(lo,hi,4)})
        check(max(ee.rooms.values())+120 < REBASE,'room memory')
        check((ee.read(VTABLE+36),ee.read(VTABLE+44))==(0x8407e0,0x840818),'sprite calls')
        check((ee.read(FILTER_VT+12),ee.read(FLOOR_VT+12))==(0x88cb98,0x8a3f00),'filter calls')
        self.dispatch = []
        ee.observers = {}
        for pc,reg in ((0x8a8b18,6),(0x8a8d58,6),(0x88cb98,6),(0x8a3f00,6),
                       (0x8407e0,4),(0x840818,4),(0x8a5aa0,6)):
            ee.observers[pc] = lambda r,fp,pc=pc,reg=reg:self.dispatch.append((pc,r[reg]))

    def set_death(self,dead):
        """Vary the leading actor only. The other sprite keeps its original state."""
        self.disc.set_death(dead)
        self.disc.install(self.ee,0)
        self.dead = dead

    def place(self,location,hpr=ZERO,scale=1.,index=0):
        """Transfer UpdateActor's list entries to a second interpreter after each move."""
        check(index in (0,1),'character index')
        ee, pe = self.ee, self.placement.ee
        rc, entries = self.placement.move(index,location,hpr,scale)
        check(rc==0, 'UpdateActor failed')
        host = self.placement.host
        world = matrix(host.actors[index].matrix)
        self.transforms[index] = world,inverse_affine(world)
        for i in self.transforms:
            addr = handle(i)
            ee.mem[addr:addr+0xb0] = pe.mem[actor(i):actor(i)+0xb0]
            ee.store(addr+0x60,i+1)
            ee.store(addr+0x80,0)
            for off in (0x98,0x9c):
                old = pe.read(actor(i)+off)
                if old in pe.live:
                    ee.store(addr+off,REBASE+old)
        for key in self.rooms:
            ee.store(ee.rooms[key]+0x68,-1,8)
        self.rooms = {}
        for key in sorted({(z,r) for z,r,_ in entries}):
            zone,room = key
            chain = scene_compare.chain(host,host.zones[zone].rooms[room].actors,'_actor')
            self.rooms[key] = [i for _,_,i in chain]
            for off in (0x68,0x6c):
                old = pe.read(pe.rooms[key]+off)
                check(old in pe.live,'missing link')
                ee.store(ee.rooms[key]+off,REBASE+old)
        for link in pe.live:
            ee.mem[REBASE+link:REBASE+link+32] = pe.mem[link:link+32]
            for off in (4,8,12,16,20,24,28):
                addr = pe.read(link+off)
                if addr in pe.live or off==4:
                    ee.store(REBASE+link+off,REBASE+addr)
        return sorted(self.rooms)

    def character_hit(self,index,a,b,radius,previous):
        world,inverse = self.transforms[index]
        def local(p):
            return transform((*p,1.),inverse)[:3]
        limit = previous.fraction if previous else 1.
        local_radius = f(radius*length(inverse[0][:3]))
        candidate = self.capsule.sweep(local(a),local(b),local_radius,limit)
        if candidate:
            t,normal,part = candidate
            normal = normalized(transform((*normal,0.),world))[:3]
            return Hit(t,normal,previous.kind if previous else -1,-1),part

    def predict(self,start,end,radius,*,floor=False,exclude=None,flags=0):
        ee = self.ee
        a,b,radius = vec(start),vec(end),f(radius)
        part,winner,visited = None,None,set()
        expected = []

        def intersect(zone,room,previous):
            nonlocal part,winner
            hit = None
            if (zone,room)==(0,206):
                ground = self.room.sweep(a,b,radius,compare=False)
                if ground and (not previous or ground.fraction < previous.fraction):
                    hit = ground._replace(normal=normalize(tuple(x+0. for x in ground.normal)))
                    part,winner = None,None
            for i in self.rooms.get((zone,room),()):
                ptr = handle(i)
                bound = self.placement.host.actors[i].sphere
                prior = hit or previous
                outside = culled(a,b,radius,bound,prior.fraction if prior else 1.)
                # Sphere tests the bound before the stamp. Ray filters first.
                if radius:
                    expected.append((0x8a8b18,ptr+0x88))
                    if outside:
                        visited.add(i)
                        continue
                if i in visited or flags & 0x14:
                    continue
                visited.add(i)
                expected.append((0x8a3f00 if floor else 0x88cb98,ptr))
                if floor or exclude==i:
                    continue
                if not radius:
                    expected.append((0x8a8d58,ptr+0x88))
                    if outside:
                        continue
                sprite = SPRITE+i*0x2000
                expected.append((0x8407e0 if radius else 0x840818,sprite))
                if radius and not (self.dead and i==0):
                    expected.append((0x8a5aa0,sprite+0x1148))
                    contact_result = self.character_hit(i,a,b,radius,prior)
                    if contact_result:
                        hit,part = contact_result
                        winner = i
            return hit

        route,best = trace_rooms(ee.world,a,b,radius,intersect)
        return route,part,best,winner,expected

    def compare(self,start,end,radius,*,floor=False,exclude=None,flags=0):
        ee = self.ee
        a,b,radius = vec(start),vec(end),f(radius)
        route,part,best,winner,expected = self.predict(a,b,radius,floor=floor,exclude=exclude,flags=flags)
        self.dispatch.clear()
        p = self.room.init(a,b,radius)
        for i in self.transforms:
            ee.store(handle(i)+0x40,flags)
        ee.store(FILTER+16,FLOOR_VT if floor else FILTER_VT)
        status = ee.scene(radius,exclude=handle(exclude),actor=handle(winner),
                          sprite=winner+1 if winner is not None else 0)
        check(route == ee.route and status==int(best is not None),'room route or hit status')
        check(expected==self.dispatch,f'EE actor dispatch {self.dispatch} vs {expected}')
        if best:
            p.fraction,p.kind,p.normal[:] = best.fraction,best.kind,best.normal
        self.room.verify(p,'character scene')
        return part,best


class CharacterWalk(StepWalk):
    """Bridge the actual Walk filter, including self-exclusion, to the other EE."""
    def __init__(self,scene):
        super().__init__()
        self.scene = scene
        self.exclude = None
        self.query = None
        original = self.m.hooks[0x8814f8]

        def filtered(r):
            self.query = self.m.read(r[6]),self.m.read(r[6]+16)
            try:
                original(r)
            finally:
                self.query = None
        self.m.hooks[0x8814f8] = filtered

    def setup(self,*args,**kwargs):
        super().setup(*args,**kwargs)
        self.m.store(WALK+0x64,handle(self.exclude))

    def frame_step(self,state,cmd,ms=200,*,exclude=None,remote=False):
        self.exclude = exclude
        self.casts = []

        def sweep(a,b,r):
            floor = r == PROBE
            if self.query is not None:
                actor_id,table = self.query
                check(table==(FLOOR_VT if floor else FILTER_VT),'linked walk filter')
                check(actor_id==(handle(exclude)&0xffffffff),'linked walk exclusion')
                part,hit = self.scene.compare(a,b,r,floor=table==FLOOR_VT,exclude=exclude)
                self.casts.append((a,b,r,part,hit))
                if hit:
                    mem = self.scene.ee.mem
                    actor_id, = struct.unpack_from('<i',mem,FILTER+4)
                    t,_,*normal = struct.unpack_from('<fi3f',mem,contact.PROBE+0x44)
                    return t,tuple(normal),actor_id
            else:
                _,part,hit,winner,_ = self.scene.predict(a,b,r,floor=floor,exclude=exclude)
                if hit:
                    return hit.fraction,hit.normal,handle(winner)

        return self.compare_process(state,ms,sweep,cmd=cmd,remote=remote)
