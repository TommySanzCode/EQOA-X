"""Collide with room geometry and the simple static sprites placed in room 206."""
import argparse
import ctypes as c
from dataclasses import dataclass
import json
import math
from pathlib import Path
import struct
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools import contact, scene_compare
from tools.collision_geometry import room206, parse
from tools.contact import COLLIDE, Face, Hit
from tools.contact_scene import SceneSweep, SIMPLE, SLOTS, POOL, FILTER, trace_rooms
from tools.ee_render import matrix, inverse_affine, transform, normalized, fl
from tools.map_systems import Evidence, OUT, check
from tools.movement import length, ContactWalk
from tools.pose_oracle import bits, real
from tools.room_trace import LAVA, object_at
from tools.scene_oracle import actor
from tools.static_actor import catalogue

BASE = 0x100000
BLOCK = 0x110000
FILTER_VT, FLOOR_VT = 0x907a50, 0x907f60


@dataclass
class Placed:
    ordinal: int
    key: int
    placement: tuple
    mesh: object
    world: tuple
    inverse: tuple
    slot: int
    pointer: int


def collision_child(data,start):
    kind,version,n,end = object_at(data,start)
    check((kind,version,n)==(0x2000,2,4),'simple sprite')
    cur = start+12
    for expected in (0x2001,0x1110,0x1200):
        tag,_,_,cur = object_at(data,cur)
        check(tag==expected,'unexpected sprite children')
    check(object_at(data,cur)[3]==end,'collision child span')
    return parse(data,cur)


class CompositeSweep(SceneSweep):
    """Group, level of detail, particle and stream-audio virtual calls."""
    def __init__(self,geo,e):
        super().__init__(geo,e)
        for addr,n in ((0x85f8d0,1184),(0x86eea8,236),(0x8718e0,16),(0x89b570,16),
                       (0x87fbd8,24),(0x80c520,120),(0x80d8e8,36),(0x80ddf8,380)):
            self.words.update({pc:e.read(pc) for pc in range(addr,addr+n,4)})

    def service(self,pc,r,f):
        if pc==0x126368:
            f[0] = bits(math.cos(real(f[12])))
        else:
            super().service(pc,r,f)


def bind_resource(ee,data,offset,slots):
    """Project the collision fields used by the four parent types in this room."""
    kind,_,_,limit = object_at(data,offset)
    if offset in slots:
        return slots[offset]
    slot = len(slots)+1
    ptr = BLOCK+0x2000*slot
    ee.store(SLOTS+12*slot,ptr)
    slots[offset] = slot,None
    tables = {0x2000:SIMPLE,0x2c00:0x9071d0,0x2a00:0x907310,
              0xc100:0x907418,0x2e00:0x907e88}
    ee.store(ptr+0x3c,tables[kind])
    mesh = ()
    if kind==0x2000:
        g = collision_child(data,offset)
        check(len(g.arrays)<0x1e00 and g.fmt==1,'simple collision buffer')
        ee.store(ptr+0x44,slot)
        g.install(ee,ptr+0x100,ptr+0x200,COLLIDE)
        ee.store(POOL+12*slot,ptr+0x100)
        mesh = (Face*len(g.triangles))(*(Face(*t[:4]) for t in g.triangles))
    elif kind in (0x2a00,0x2c00):
        container = object_at(data,offset+12)[3]
        tag,_,count,table = object_at(data,container)
        check(tag==kind+0x20 and object_at(data,table)[0]==kind+0x30,'child tags')
        n, = struct.unpack_from('<I',data,table+12)
        stride = 32 if kind==0x2c00 else 8
        check(n==count and table+16+stride*n==limit,'child count')
        pos = container+12
        keys = {}
        for _ in range(n):
            keys[struct.unpack_from('<I',data,pos+24)[0]] = pos
            pos = object_at(data,pos)[3]
        check(pos==table and len(keys)==n,'child keys')
        ee.store(ptr+(0x40 if kind==0x2c00 else 0x44),n)
        for j in range(n):
            src = table+16+j*stride
            key, = struct.unpack_from('<I',data,src)
            handle,child = bind_resource(ee,data,keys[key],slots)
            if kind==0x2c00:
                dest = ptr+0x44+j*32
                ee.store(dest,handle)
                ee.mem[dest+4:dest+32] = data[src+4:src+32]
                # The one collidable child uses identity. The second is a particle.
                if j==0:
                    check(struct.unpack_from('<7f',data,src+4)==(0,0,0,1,0,0,0),
                          'unexpected group child transform')
                    mesh = child
                else:
                    check(not child and object_at(data,keys[key])[0]==0xc100,'particle child')
            else:
                check(not child,'expected empty LOD buffers')
                # ParseLODSpriteLevels stores distance before the resolved ID.
                ee.store(ptr+0x48+8*j,struct.unpack_from('<I',data,src+4)[0])
                ee.store(ptr+0x4c+8*j,handle)
    slots[offset] = slot,mesh
    return slot,mesh


class StaticScene:
    """Transfer occupancy records from UpdateActor into the scene sweep fixture."""
    def __init__(self, lib, placement_lib, complete=False):
        data = LAVA.read_bytes()
        directory,_,_,rooms,kinds = catalogue(data)
        geo,e = room206(),Evidence()
        self.ee = ee = (CompositeSweep if complete else SceneSweep)(geo,e)
        self.m = contact.Comparison(lib,geo,ee)
        self.lib = lib
        self.placement = placement = scene_compare.Comparison(placement_lib,e,ee.world,count=14)
        pe = placement.ee
        check(max(ee.rooms.values())+120<BASE,'guest actor region')
        check(ee.read(FILTER_VT+12)==0x88cb98,'VISceneFilter vtable')
        check(ee.read(FLOOR_VT+12)==0x8a3f00,'floor vtable')
        for start,end in ((0x88cb98,0x88cba8),(0x8a3f00,0x8a3f28),(0x882ae0,0x882b00)):
            ee.words.update({pc:e.read(pc) for pc in range(start,end,4)})
        ee.store(FILTER+16,FILTER_VT)
        self.actors = []
        slots = {}
        for ordinal,rec in enumerate(rooms[206]):
            if not complete and kinds[rec.key]!=0x2000:
                continue
            offset = directory[rec.key][0]
            delta = 16 if kinds[rec.key]==0x2e00 else 28
            box = struct.unpack_from('<6f',data,offset+delta)
            slot,mesh = bind_resource(ee,data,offset,slots)
            i = len(self.actors)
            placement.set_box(box)
            v = rec.placement
            rc,links = placement.move(i,v[:3],v[3:6],v[6])
            check(rc==0 and (0,206,i) in links,'room actor placement')
            p = BASE+i*0x200
            model = matrix(placement.host.actors[i].matrix)
            self.actors.append(Placed(ordinal,rec.key,v,mesh,model,inverse_affine(model),slot,p))
            ee.mem[p:p+0xb0] = pe.mem[actor(i):actor(i)+0xb0]
            ee.store(p+0x60,slot)
            ee.store(p+0x80,0)
        self.rooms = {}
        # Rebase list links. The host comparison uses the independent C order.
        for z,r,i in pe.records():
            self.rooms.setdefault((z,r),[])
            src,dest = pe.rooms[z,r],ee.rooms[z,r]
            head = pe.read(src+0x68)
            ee.store(dest+0x68,BASE+head)
            ee.store(dest+0x6c,BASE+pe.read(src+0x6c))
            self.rooms[z,r] = [v[-1] for v in scene_compare.chain(placement.host,
                                  placement.host.zones[z].rooms[r].actors,'_actor')]
        for addr in pe.live:
            dest = BASE+addr
            ee.mem[dest:dest+32] = pe.mem[addr:addr+32]
            i = pe.node(addr)[2]
            ee.store(dest+4,self.actors[i].pointer)
            for off in (8,12,16,20,24,28):
                old = pe.read(addr+off)
                if old in pe.live:
                    ee.store(dest+off,BASE+old)
        expected = list(range(14)) if complete else [3,8,9,10,11]
        check([a.ordinal for a in self.actors]==expected,'room 206 selection')

    def object_hit(self, obj, start, end, radius, previous):
        if not obj.mesh:
            return None
        def convert(v):
            return transform((*v,1.),obj.inverse)[:3]
        local_radius = fl(radius*length(obj.inverse[0][:3]))
        p = self.m.init(convert(start),convert(end),local_radius,False)
        if previous:
            p.fraction,p.kind = previous.fraction,previous.kind
        index = c.c_size_t()
        if self.lib.eqoa_probe_mesh(p,obj.mesh,len(obj.mesh),index):
            normal = normalized(transform((*p.normal,0.),obj.world))[:3]
            return Hit(p.fraction,normal,p.kind,index.value)

    def compare(self, start, end, radius, excluded=-1, flags=0, floor=False, sprite_type=0):
        ee = self.ee
        seen = set()
        winner = None
        start,end,radius = tuple(map(fl,start)),tuple(map(fl,end)),fl(radius)

        def intersect(z,r,best):
            nonlocal winner
            hit = None
            if (z,r)==(0,206):
                room = self.m.sweep(start,end,radius,False)
                if room and (best is None or room.fraction<best.fraction):
                    hit = room._replace(normal=normalized(tuple(v+0. for v in room.normal)))
                    winner = None
            for i in self.rooms.get((z,r),[]):
                obj = self.actors[i]
                reject = sprite_type==5 if floor else obj.ordinal==excluded
                if i in seen or reject or flags & 0x14:
                    continue
                seen.add(i)
                candidate = self.object_hit(obj,start,end,radius,hit or best)
                if candidate:
                    winner,hit = obj,candidate
            return hit

        route,best = trace_rooms(ee.world,start,end,radius,intersect)
        omit = 0
        ee.store(FILTER+16,FLOOR_VT if floor else FILTER_VT)
        for obj in self.actors:
            ee.store(obj.pointer+0x40,flags)
            ee.store(ee.read(SLOTS+obj.slot*12)+0x34,sprite_type)
            if obj.ordinal==excluded:
                omit = obj.pointer
        p = self.m.init(start,end,radius)
        status = ee.scene(radius,exclude=omit,actor=winner.pointer if winner else 0,
                          sprite=winner.slot if winner else 0)
        check(route==ee.route and status==int(best is not None),'actor route or status')
        if best:
            p.fraction,p.kind,p.normal[:] = best.fraction,best.kind,best.normal
        self.m.verify(p,'placed object')
        return winner.ordinal if winner else None,best


def audit():
    from dataclasses import asdict
    from functools import lru_cache
    records = []
    with contact.library() as lib, scene_compare.library() as slots:
        m = StaticScene(lib,slots)
        walk = ContactWalk()
        for obj in m.actors:
            x,y,z = obj.placement[:3]
            top,base = (x,y+6,z),(x,y-2,z)
            casts = []
            for r in (0.,.6):
                for option in ({},{'excluded':obj.ordinal},{'flags':4},{'flags':16},
                               {'floor':True},{'floor':True,'sprite_type':5}):
                    ordinal,hit = m.compare(top,base,r,**option)
                    expected = obj.ordinal if not option or option=={'floor':True} else None
                    check(ordinal==expected and hit,'static sprite filter')
                    casts.append(dict(radius=r,option=option,winner=ordinal,hit=hit._asdict()))

            @lru_cache(None)
            def sweep(a,b,r):
                ordinal,hit = m.compare(a,b,r,floor=b[1]<a[1])
                if hit:
                    ptr = next((o.pointer for o in m.actors if o.ordinal==ordinal),-1)
                    return hit.fraction,hit.normal,ptr

            a,b = (x-3,y+.6,z),(x,y+.6,z)
            movement = walk.compare(a,b,sweep,flags=1)
            records.append(dict(ordinal=obj.ordinal,key=f'{obj.key:08x}',placement=obj.placement,
                                matrix=obj.world,triangles=len(obj.mesh),start=top,end=base,
                                casts=casts,move=dict(start=a,target=b,result=asdict(movement),
                                                     requests=walk.contacts.copy())))
        return dict(scope='LAVASTM 206 room and five simple static actors. Other kinds absent. '
                    'Injected resource slots, filter type and movement targets.',
                    actors=records,steps=m.ee.steps,pcs=len(m.ee.visited),
                    placement_steps=m.placement.ee.steps,walk_steps=walk.m.steps)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true',help='create missing report')
    args = parser.parse_args()
    report = audit()
    payload = (json.dumps(report,indent=2)+'\n').encode()
    path = OUT/'contact_actor.json'
    if args.write and not path.exists():
        path.write_bytes(payload)
    check(payload==path.read_bytes(),'actor contact evidence changed')
    print(len(report['actors']),'static colliders,',report['steps'],'contact instructions')
