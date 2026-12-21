"""Bounded linked-instruction oracle for controlled actor and room lists."""
from functools import lru_cache
import struct

from .raster_oracle import RasterEE, RASTER, IDENTITY
from .pose_oracle import BASE, Word, bits
from .ee_render_oracle import boot, BOOT
from .visibility import Actor

SCENE, TABLE, CAMERA = 0x3000, 0x8200, 0x8800
QUERY, ORIGIN, CLIP = 0x20200, 0x20300, SCENE+0x510
ENTRIES, PLANES, POINTS = 0x21000, 0x22000, 0x23000
ZONE, ROOM, NODES, LEAF, VARS = 0x24000, 0x25000, 0x26000, 0x27000, 0x28000
COLOR_TABLE, COLORS, FILTER = 0x29000, 0x29100, 0x29200
EYE = (0.,0.,0.)
LIGHT = (.125,.25,.5,1.)
BOX = (-10.,-10.,-10.,10.,10.,10.)
SIMPLE, SKIN_VT, QUERY_VT = 0x907ad0, 0x907b58, 0x907a88
FRAME = 19
# Include the full linked query red-black tree and dynamic arrays, excluding
# unrelated member functions between vector Add and VISceneQuery::Init.
SIZES = {
    0x80b950:252, 0x80c520:120, 0x822028:48,
    0x83ac18:20, 0x83ac30:1128, 0x83bd88:64, 0x83c060:252, 0x83c160:156,
    0x83c250:88, 0x87ed90:108, 0x87f7a8:236, 0x8801f0:24, 0x880490:116,
    0x882708:32, 0x882b20:128, 0x885da0:472, 0x8869d0:636, 0x886fb0:356,
    0x889bb8:76, 0x88aab0:240, 0x88b780:0x88c9a4-0x88b780,
    0x88cc10:0x88cd44-0x88cc10, 0x88cd98:100, 0x88ced8:80,
    0x88d098:112, 0x88d308:88, 0x88d430:28, 0x88e0d8:120, 0x8adbd8:436,
    0x8b10d0:496, 0x8b38d0:152
}


def put_floats(m, addr, values):
    struct.pack_into('<'+str(len(values))+'f', m.mem, addr, *values)


@lru_cache(maxsize=1)
def boot_copy():
    return struct.unpack_from('<9I', boot(), 0x119a70-BOOT)


class VisibilityEE(RasterEE):
    def __init__(self):
        super().__init__()
        self.words.update({a:Word.unpack_from(self.image, a-BASE)[0] for pc,n in SIZES.items()
                           for a in range(pc, pc+n, 4)})
        self.words.update({0x119a70+4*i:w for i,w in enumerate(boot_copy())})
        if [self.read(SIMPLE+28), self.read(SKIN_VT+28), self.read(QUERY_VT+12)] != [
                0x88e0d8, 0x88f000, 0x88ccb0]:
            raise ValueError('unexpected linked vtables')
        self.reset()

    def reset(self, eye=EYE, frame=FRAME):
        self.mem[:0x30000] = bytes(0x30000)
        self.mem[CAMERA+0x30:CAMERA+0x70] = IDENTITY
        self.scratch[:] = bytes(len(self.scratch))
        self.calls.clear()
        self.draw_matrices = []
        self.shadows, self.filters, self.allocations, self.portals = [], [], [], []
        self.draw_result = self.portal_result = 0
        self.heap, self.fail_alloc, self.reject = 0x30000, False, set()
        self.store(SCENE+0x544, frame)
        self.store(SCENE+0x3ec, TABLE)
        self.store(SCENE+0x4ba0, RASTER)
        self.store(SCENE+0x444, -1)
        self.store(SCENE+0x448, -1)
        self.store(SCENE+0x187c, bits(100.))
        self.store(SCENE+0x434, COLOR_TABLE)
        self.store(COLOR_TABLE, COLORS)
        self.store(COLORS+8, 1)
        self.store(COLORS+12, COLORS+32)
        self.store(COLORS+32, 531)
        self.store(CLIP+8, ENTRIES)
        self.store(CLIP+0x14, POINTS)
        self.store(CLIP+0x20, PLANES)
        self.store(QUERY+0x24, QUERY_VT)
        put_floats(self, CAMERA+0x1c, eye)
        self.clip([])

    def store(self, addr, value, n=4):
        # Mask signed scalar register stores before copying to scratchpad.
        super().store(addr, value & ((1 << (8*n))-1), n)

    def clip(self, planes):
        # A rejecting first entry checks that the final stack item is used.
        self.store(CLIP, 2)
        self.store(ENTRIES, 1)
        self.store(ENTRIES+16, len(planes))
        self.store(ENTRIES+20, 1)
        put_floats(self, PLANES, (0.,0.,0.,1000.))
        for i, plane in enumerate(planes):
            put_floats(self, PLANES+16*(i+1), plane)

    def actor(self, actor: Actor, vt=SIMPLE, color=-1):
        a = actor.handle
        self.mem[a:a+64] = IDENTITY
        put_floats(self, a+48, actor.position)
        self.store(a+0x40, actor.flags)
        put_floats(self, a+0x44, actor.position)
        self.store(a+0x60, actor.sprite)
        self.store(a+0x6c, color)
        put_floats(self, a+0x70, LIGHT)
        self.store(a+0x80, actor.stamp)
        put_floats(self, a+0x88, actor.sphere)
        sprite = 0x18000 + actor.sprite*128
        self.store(TABLE+12*actor.sprite, sprite)
        self.store(sprite+0x30, bits(actor.distance))
        self.store(sprite+0x34, actor.kind)
        self.store(sprite+0x3c, vt)
        self.store(sprite+0x40, 17 if vt==SIMPLE else 0)
        self.store(sprite+0x44, 27)
        self.store(sprite+0x48, 37+actor.sprite)
        return sprite

    def room(self, actors, box=BOX, radius=20., room_sprite=-1):
        self.store(SCENE+0x50, ZONE)
        self.store(ZONE+0x60, ROOM)
        self.store(ZONE+0x50, LEAF)
        self.store(ROOM+0x68, NODES if actors else -1)
        self.store(ROOM+0x1c, room_sprite)
        put_floats(self, ROOM+4, box)
        for i, actor in enumerate(actors):
            self.store(NODES+24*i+4, actor.handle)
            self.store(NODES+24*i+16, NODES+24*(i+1) if i+1<len(actors) else -1)
        for off, val in ((4,SCENE), (12,CAMERA), (16,RASTER), (20,CLIP), (48,-1), (52,bits(radius))):
            self.store(VARS+off, val)

    def init_query(self, limit, eye=EYE, radius=20., reject=None):
        if self.run(0x88cc10, QUERY, limit) != 0:
            raise ValueError('query allocation failed')
        if reject is not None:
            self.reject = reject
            self.store(QUERY+0x24, FILTER)
            self.store(FILTER+8, -8, 2)
            self.store(FILTER+12, 0x300)
        put_floats(self, ORIGIN, (*eye, radius))

    def handles(self):
        count = self.run(0x88d430, QUERY)
        return [self.run(0x88d438, QUERY, i) for i in range(count)]

    def service(self, pc, r, f):
        if pc in (0x81f698, 0x81f880):
            self.draw_matrices.append(bytes(self.scratch[:64]))
        if pc == 0x8e0ad8:
            n = r[4]
            if n <= 0 or self.heap+n > 0x40000:
                raise ValueError('unexpected allocation')
            self.allocations.append(n)
            r[2] = 0 if self.fail_alloc else self.heap
            if not self.fail_alloc:
                self.mem[self.heap:self.heap+n] = bytes(n)
                self.heap += (n+15)&~15
        elif pc == 0x8e0a60:
            r[2] = 0
        elif pc in (0x8b12c0, 0x8b3968):
            self.portals.append((pc,*r[4:6]))
            r[2] = self.portal_result
        elif pc == 0x8aaa70:
            r[2] = 0
        elif pc == 0x8ad450:
            self.store(r[6], 0)
            self.store(r[7], 0)
            r[2] = 0
        elif pc == 0x300:
            if r[4:6] != [QUERY-8, SCENE]:
                raise ValueError('filter adjustment')
            self.filters.append(r[6])
            r[2] = int(r[6] in self.reject)
        elif pc == 0x81f880:
            self.calls.append((pc,*r[4:9]))
            r[2] = self.draw_result
        elif pc == 0x87ee00:
            self.shadows.append(r[5])
            r[2] = 0
        else:
            super().service(pc, r, f)

