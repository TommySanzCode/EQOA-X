"""Execute linked SUPPORT instructions on bounded ESF samples using the room harness."""
import struct

from .collision_geometry import room206, LAVA, check
from .room_trace import RoomEE, PARSER, ZONE
from .map_systems import Evidence


COLLIDE, POOL, QUERY, TABLE = 0x180000, 0x180300, 0x180400, 0x180800
SLOT = 7


class GeometryEE(RoomEE):
    def __init__(self, evidence, data, translations):
        super().__init__(evidence, data, slots=(17, 6, 11))
        for lo, hi in ((0x8506d8, 0x850db8), (0x8a4af8, 0x8a5550),
                       (0x8a57d0, 0x8a5868), (0x8aa490, 0x8aa5a0),
                       (0x854df8, 0x854f20), (0x83a9d8, 0x83ab18),
                       (0x80a7a0, 0x80aa40), (0x8a5948, 0x8a5978),
                       (0x8a5d90, 0x8a5e08), (0x8a5e80, 0x8a69e0)):
            self.words.update((pc, evidence.read(pc)) for pc in range(lo, hi, 4))
        self.store(PARSER+0x14, COLLIDE)
        self.store(PARSER+0x1c, ZONE)
        self.store(ZONE+0x54, len(translations))
        self.store(ZONE+0x58, TABLE)
        check(len(translations) <= 32, "collider translation extent")
        for i, t in enumerate(translations):
            struct.pack_into('<3f', self.mem, TABLE+12*i, *t)
        if translations:
            check(self.run(0x8a5948, COLLIDE, len(translations), TABLE) == 0, "translations")
        struct.pack_into('<6i', self.mem, COLLIDE+0x210, 0, 8, POOL, SLOT, -1, -1)
        self.store(POOL+12*SLOT+4, -1)
        self.faces = []
        self.culls = []

    def check_translations(self, data, pos, shifts):
        """Load a fresh zone array, then copy it into the collider."""
        self.store(ZONE+0x54, 0)
        self.store(ZONE+0x58, 0)
        self.data = data
        try:
            check(self.parse(0x854df8, pos, ZONE)==0, "zone translations")
        finally:
            self.data = None
        size = self.read(ZONE+0x54)
        table = self.read(ZONE+0x58)
        check(size == len(shifts) <= 32, "zone translation count")
        if size:
            check(self.run(0x8a5948, COLLIDE, size, table)==0, "collider translation copy")
            expected = b''.join(struct.pack('<3f', *v) for v in shifts)
            for p in (table, COLLIDE+0x90):
                check(self.mem[p:p+size*12] == expected, "zone translation bytes")

    def service(self, pc, r, f):
        if pc == 0x8a89c0:
            self.culls.append(r[6])
            r[2] = 0
        elif pc == 0x8a7540:
            points = [struct.unpack_from('<3f', self.mem, addr) for addr in r[7:10]]
            self.faces.append((*points, (r[6]+32768) % 65536 - 32768))
            r[2] = 0
        else:
            super().service(pc, r, f)


def verify(e=None, sample=None):
    g = room206() if sample is None else sample[0]
    cpu = GeometryEE(e or Evidence(), LAVA.read_bytes(), g.translations)
    if sample is None:
        cpu.load()
        check(cpu.read(cpu.sprite_ptr+0x44) == SLOT, "sprite collision handle")
    else:
        cpu.data = sample[1]
        check(cpu.parse(0x8506d8, 0) == SLOT, "pool handle")
    check(0x8506d8 in cpu.visited and not cpu.services[0x8506d8], "collision parser substituted")
    buf = cpu.read(POOL+12*SLOT)
    storage = cpu.read(buf+0x58)
    for addr, expected in ((buf, g.header(storage)), (storage, g.arrays)):
        actual = cpu.mem[addr:addr+len(expected)]
        if actual != expected:
            i = next(i for i, (a, b) in enumerate(zip(actual, expected)) if a != b)
            raise AssertionError(f"{addr:x}+{i:x}: {actual[i:i+16].hex()} != {expected[i:i+16].hex()}")
    cpu.store(QUERY+0x30, 0x3f800000)
    cpu.run(0x8a5d90, COLLIDE, QUERY, buf, step_limit=1000000)
    check(cpu.faces == [t[:4] for t in g.triangles], "triangle traversal")
    check(len(cpu.culls) == 1+sum(g.counts[:2]), "bound traversal")
    return cpu
