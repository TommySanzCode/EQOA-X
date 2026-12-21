"""Original scene, world, zone and simple-sprite calls with one resident room."""
import struct
from .contact import ContactEE, COLLIDE, BUFFER, PROBE
from .ee_render_oracle import boot, BOOT
from .map_systems import check, Evidence
from .pose_oracle import BASE
from .scene_disc import load_world
from .scene_oracle import SceneEE, ZONES

SCENE, SLOTS, SPRITE, POOL, FILTER, TRANSLATIONS = 0xa000,0x9000,0x9100,0x9200,0x9300,0x9400
IDENTITY, SIMPLE = 0x8ff520,0x907ad0
RANGES = ((0x8814f8,0x881650),(0x885a70,0x885da0),(0x88e150,0x88e190),
          (0x8abdc8,0x8ac548),(0x8b0390,0x8b0e60),(0x8a58f8,0x8a5d90),
          (0x80c4f0,0x80c520),(0x80c980,0x80cb30),(0x8174b8,0x817560))


class SceneSweep(ContactEE):
    """Only 0:206 has a sprite. Both partition trees and every room are mapped."""
    def __init__(self, geo, evidence=None):
        e = evidence or Evidence()
        super().__init__(e)
        self.words.update({a:e.read(a) for low,high in RANGES for a in range(low,high,4)})
        elf = boot()
        for pc, size in ((0x1197b0,44),(0x119a70,36)):
            self.words.update({a:struct.unpack_from('<I',elf,a-BOOT)[0]
                               for a in range(pc,pc+size,4)})
        self.image = bytearray(self.image)
        self.rooms = {}
        self.route = []
        self.world = load_world()
        SceneEE.install_trees(self,SCENE,self.world,1)
        # Zone constructor 008afc34 calls Identity on the shared matrix.
        self.run(0x80c4f0,IDENTITY)
        self.store(SCENE+0x48,1)
        self.store(SCENE+0x544,11)
        self.store(SCENE+0x50,ZONES)
        self.store(SCENE+0x4ba8,COLLIDE)
        self.store(SCENE+0x3ec,SLOTS)
        self.store(COLLIDE+0x218,POOL)
        self.store(POOL,BUFFER)
        self.store(SLOTS,SPRITE)
        self.store(SPRITE+0x3c,SIMPLE)
        check((self.read(SIMPLE+36),self.read(SIMPLE+44))==(0x88e150,0x88e170),
              'simple sprite dispatch')
        for key,addr in self.rooms.items():
            self.store(addr+0x1c,0 if key==(0,206) else -1)
        self.store(ZONES+0x54,len(geo.translations))
        self.store(ZONES+0x58,TRANSLATIONS)
        for j,xyz in enumerate(geo.translations):
            struct.pack_into('<3f',self.mem,TRANSLATIONS+j*12,*xyz)

    def store(self,addr,value,n=4):
        if IDENTITY <= addr <= IDENTITY+64-n:
            self.image[addr-BASE:addr-BASE+n] = value.to_bytes(n,'little')
        else:
            if addr in getattr(self,'tracking',{}):
                self.route.append(self.tracking[addr])
            super().store(addr,value,n)

    def service(self,pc,r,f):
        if pc == 0x1309bc:
            dest,src,n = r[4:7]
            check((dest,src,n)==(COLLIDE+0x90,TRANSLATIONS,72),'zone translations')
            self.mem[dest:dest+n] = self.mem[src:src+n]
            r[2] = dest
        else:
            super().service(pc,r,f)

    def scene(self, sphere, *, exclude=0x55555555, actor=0, sprite=0):
        self.route.clear()
        self.mem[FILTER:FILTER+16] = b'\x55'*16
        self.store(FILTER,exclude)
        self.mem[COLLIDE+0x90:COLLIDE+0xd8] = bytes(72)
        seq = self.read(SCENE+0x48),self.read(SCENE+0x544)
        hit = self.run(0x8814f8 if sphere else 0x8815a8,SCENE,PROBE,FILTER,
                       step_limit=4000000)
        check((self.read(SCENE+0x48),self.read(SCENE+0x544))==(seq[0]+1,seq[1]+1),
              'world/scene stamps')
        check(len(set(self.route))==len(self.route),'duplicate room test')
        expected = struct.pack('<iii',actor or -1,sprite,-1) if hit else b'\x55'*12
        check(self.mem[FILTER+4:FILTER+16]==expected,'scene filter')
        return hit


def trace_rooms(world, start, end, radius, intersect):
    """Near child first. A hit shortens the end used for remaining splits."""
    from .scene_disc import NODE, LEAF, MASK
    from .movement import point, dot, f, vec
    start, end = vec(start), vec(end)
    limit, margin = end, f(f(radius)+0.03125)
    seen, route = set(), []
    best = None

    def descend(tree, token, zone=None):
        nonlocal limit, best
        i = token & MASK
        if token & LEAF:
            key, = struct.unpack_from('<I',tree.leaves,i*tree.stride)
            if zone is None:
                part = world.zones[key].tree
                descend(part,0 if part.nodes else LEAF,key)
            elif (zone,key) not in seen:
                seen.add((zone,key))
                route.append((zone,key))
                hit = intersect(zone,key,best)
                if hit:
                    best = hit
                    limit = point(start,end,hit.fraction)
            return
        *normal,d,positive,negative = NODE.unpack_from(tree.nodes,i*NODE.size)

        def distance(v):
            return f(dot(v,normal)+d)

        a,b = distance(start),distance(limit)
        if a > margin and b > margin:
            descend(tree,positive,zone)
        elif a < -margin and b < -margin:
            descend(tree,negative,zone)
        elif a > 0:
            descend(tree,positive,zone)
            if a < margin or distance(limit) < margin:
                descend(tree,negative,zone)
        else:
            descend(tree,negative,zone)
            if a > -margin or distance(limit) > -margin:
                descend(tree,positive,zone)

    descend(world.tree,0 if world.tree.nodes else LEAF)
    return route, best


def compare_scene(m, start, end, radius):
    """Compare both tree traversal and the final scene-level contact."""
    from .movement import normalize
    ee = m.ee

    def intersect(zone,room,previous):
        if (zone,room) != (0,206):
            return None
        # One identity-transformed resident sprite, final VIVect4 normalization.
        hit = m.sweep(start,end,radius,compare=False)
        if hit:
            return hit._replace(normal=normalize(tuple(x+0. for x in hit.normal)))

    route, best = trace_rooms(ee.world,start,end,radius,intersect)
    p = m.init(start,end,radius)
    status = ee.scene(radius)
    check(route==ee.route,f'room route EE {ee.route} vs model {route}')
    check(status==int(best is not None),'scene hit')
    if best:
        p.fraction, p.kind, p.normal[:] = best.fraction,best.kind,best.normal
    m.verify(p,'scene')
    return best
