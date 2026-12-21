"""Local CLIENT motion reconstruction and synthetic comparison to linked EE words.

No server observations. This comparison stops at each entry to UpdateActor.
Run from the project root after linking and generating the Ghidra catalogue.
"""
from dataclasses import dataclass
import json
import math
from pathlib import Path
import struct
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.world_index import machine, Evidence, CLIENT, OUT, check
from tools.world_state import CreatureUpdate
from tools.frame_ee import signed

SCENE = CLIENT + 0x7590
ENTITY, ACTOR, SPRITE, SLOT_TABLE, SOURCE = 0x80000, 0x90000, 0xa0000, 0xb0000, 0xc0000
CLOCK = 0x1fffffff0   # 200 ms window crosses the low word boundary
INITIAL = (5434., 48., 5295.)
HPR = (-2.875, 0.325, 0.625)
ZERO = (0., 0., 0.)
ROUTINES = (
    0x50fc68, 0x511810, 0x50de50, 0x510468, 0x50fec8, 0x50fe98, 0x50fee8,
    0x50ff20, 0x50ff28, 0x50ff48, 0x50ff50, 0x50ff98, 0x50ffd8, 0x512048,
    0x511fa0, 0x8827c0, 0x882810, 0x882858, 0x412940, 0x412af8, 0x50efb8,
    0x50ef78, 0x508390, 0x5084c0, 0x83ce60, 0x83c740, 0x83ce88, 0x83d0f8,
    0x816bd8, 0x88cb20, 0x88cb58, 0x88cb78, 0x83c9b0, 0x882ae0, 0x882b00,
    0x882ad8, 0x87fbd8, 0x8a3c10, 0x8a3d88, 0x8a10b8, 0x8a2498, 0x8a3b20,
    0x8a3478, 0x8a1258,
)


def bits(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


def value(x):
    return struct.unpack('<f', struct.pack('<I', x & 0xffffffff))[0]


def f(x):
    return value(bits(x))


def add(a, b):
    return tuple(f(x+y) for x, y in zip(a, b))


def difference(a, b):
    return tuple(f(x-y) for x, y in zip(a, b))


def scaled(a, k):
    return tuple(f(x*k) for x in a)


def wrap(angle):
    """00511fa0 on bounded input from the two placement records."""
    pi = value(0x40490fdb)
    if not math.isfinite(angle) or abs(angle)>100:
        raise ValueError('outside tested angle domain')
    while angle < -pi:
        angle = f(angle+2*pi)
    while angle >= pi:
        angle = f(angle-2*pi)
    return angle


@dataclass(frozen=True)
class Correction:
    position: tuple
    angles: tuple
    deadline: int
    window: int

    @classmethod
    def receive(cls, previous, target, tick, period, *, reset=False, same_velocity=False):
        """0041f838 after the virtual read. Both positions use world coordinates."""
        if period <= 0 or period > 0x3fffffff:
            raise ValueError('invalid period')
        pos = ZERO if reset or same_velocity else difference(previous[0], target[0])
        rot = ZERO if reset else tuple(map(wrap, difference(previous[1], target[1])))
        return cls(pos, rot, tick+period*2, period*2)

    def commit(self, current, tick, *, enabled=True, level=False):
        """00412af8. The upper weight is deliberately unbounded."""
        weight = f(f(self.deadline-tick) / self.window) if enabled else 0.
        weight = max(0., weight)
        pos = add(current[0], scaled(self.position, weight))
        rot = add(current[1], scaled(self.angles, weight))
        return pos, (rot[0], 0., 0.) if level else rot


def extrapolate(position, velocity, elapsed, hit=None):
    """00508390 and simple vertical sweep in 005084c0. Supply hit fraction or None."""
    p = add(position, scaled(velocity, f(signed(elapsed)*f(.001))))
    if hit is not None:
        x, y, z = p
        start, end = f(y+1.5), f(y-1.5)
        p = (x, f(f(start+f(f(end-start)*hit))-f(.1)), z)
    return p


def creature(walk=True, velocity=(8, 0, 4), angles=(120, 8), hidden=False,
             target=(5438., 42., 5293.), flags=0):
    """156-byte invented stable-key record. No transport header or account data."""
    buf = bytearray(156)
    buf[:9] = b''.join(int(x*128).to_bytes(3, 'big', signed=True) for x in target)
    struct.pack_into('<bb', buf, 9, *angles)
    struct.pack_into('<f', buf, 30, 1.)
    struct.pack_into('<3b', buf, 34, *velocity)
    struct.pack_into('<I', buf, 57, flags)
    buf[135] = int(walk)
    struct.pack_into('<H', buf, 140, 0x200 if hidden else 0)
    return bytes(buf)


class Trace:
    def __init__(self, evidence=None):
        e = evidence if evidence is not None else Evidence()
        m = self.m = machine(e)
        m.words.update({pc:e.read(pc) for a in ROUTINES for pc in e.body(a)})
        m.words.update({pc:e.read(pc) for pc in range(0x4121e4, 0x4121f4, 4)})
        self.period = m.read(0x523168)
        check(self.period == 100, 'CLIENT correction period')
        self.hashes = e.hashes
        self.seen = []
        self.contacts = []
        self.sprite_visits = []
        self.steps = []
        self.hit = None
        self.failure = False
        def math2(op):
            def call(r):
                m.f[0] = bits(op(value(m.f[12]), value(m.f[13])))
            return call

        def copy(r):
            dst, src, length = r[4:7]
            check(SOURCE <= src <= src+length <= SOURCE+162, 'fixture copy')
            if length:
                m.store(dst, m.read(src, length), length)
            r[2] = dst

        def observe(r):
            check(r[4:6] == [SCENE, ACTOR], 'scene update receiver')
            self.seen.append((r[31]-8, self.vec(ACTOR+0x44), self.vec(ACTOR+0x50)))
            r[2] = -1 if self.failure else 0

        def sweep(r):
            check(r[4] == SCENE, 'collision receiver')
            p = r[5]
            self.contacts.append((self.vec(p), self.vec(p+12), value(m.read(p+0x58))))
            if self.hit is not None:
                m.store(p+0x44, bits(self.hit))
            r[2] = int(self.hit is not None)

        def process(r):
            self.sprite_visits.append((r[4],r[6],self.vec(r[6])))

        m.hooks = {
            0x1309bc:copy, 0x8878b8:observe, 0x8814f8:sweep,
            0x513c70:lambda r: m.f.__setitem__(0,bits(r[4])),
            0x127328:math2(math.pow), 0x1271e8:math2(math.fmod),
            0x8a3328:lambda r: None, 0x8a2a78:lambda r: None,
            0x8a21b0:lambda r: None, 0x83dda0:lambda r: None, 0x8401d8:process,
        }
        m.watch[0x8a2498] = lambda r: self.steps.append(value(m.f[12]))

    def vec(self, addr):
        return struct.unpack_from('<3f', self.m.mem, addr)

    def put(self, addr, vec):
        struct.pack_into('<3f', self.m.mem, addr, *vec)

    def setup(self, slot=23, *, local=False, absent=False, prior=ZERO, kind=0x82):
        self.slot = slot
        self.kind = kind
        self.seen.clear()
        self.contacts.clear()
        self.sprite_visits.clear()
        self.steps.clear()
        m = self.m
        m.mem[CLIENT:CLIENT+0x30000] = bytes(0x30000)
        m.mem[ENTITY:ENTITY+0x2c0] = bytes(0x2c0)
        m.store(CLIENT+0x7500+4*slot, ENTITY)
        m.store(CLIENT+0x71f8, 46 if local else 45)
        m.store(CLIENT+0x7568, CLOCK, 8)
        m.store(CLIENT+0x2bd4c, 1)
        m.store(SCENE+0x480, CLOCK, 8)
        m.store(SCENE+0x3ec, SLOT_TABLE)
        m.store(SLOT_TABLE, SPRITE)
        m.store(SPRITE+0x34, 5)
        m.store(ENTITY+0xc, 46)
        m.store(ENTITY+0x54, 0x53ec80 if kind==0x82 else 0x53f458)
        m.store(ENTITY+0x30, SCENE)
        m.store(ENTITY+0x24, -1 if absent else ACTOR)
        m.store(ENTITY+0x38, -1)
        m.store(ENTITY+0x1c, bits(1.))
        m.store(ACTOR+0x5c, bits(1.))
        m.store(ACTOR+0x40, 0xb4)
        self.put(ACTOR+0x44, INITIAL)
        self.put(ACTOR+0x50, HPR)
        self.put(ENTITY+0x218, prior)
        m.run(0x8a3c10, ENTITY+0x78)

    def receive(self, record):
        data = struct.pack('<BIB',1,46,self.kind) + record
        self.m.mem[SOURCE:SOURCE+len(data)] = data
        self.m.run(0x41f298, CLIENT, self.slot, SOURCE, len(data))

    def frame(self, ms, *, advance=False, smooth=True):
        m = self.m
        m.store(CLIENT+0x7568, CLOCK+ms, 8)
        m.store(SCENE+0x480, CLOCK+ms, 8)
        m.store(CLIENT+0x2bd48, int(advance))
        m.store(CLIENT+0x2bd4c, int(smooth))
        self.seen.clear()
        m.run(0x4121e4, registers={21:CLIENT}, stop=0x4121f4)
        return self.vec(ACTOR+0x44), self.vec(ACTOR+0x50)

    def correction(self):
        return Correction(self.vec(CLIENT+0x71fc+self.slot*12),
                          self.vec(CLIENT+0x731c+self.slot*12),
                          self.m.read(CLIENT+0x7440+self.slot*8, 8), self.period*2)


def report():
    t = Trace()
    t.setup()
    record = creature()
    target = CreatureUpdate.read(record)
    previous = t.vec(ACTOR+0x44), t.vec(ACTOR+0x50)
    t.receive(record)
    state = target.position, tuple(map(f, target.angles))
    correction = Correction.receive(previous, state, CLOCK, t.period)
    check(t.correction()==correction, 'receiver offsets')
    frames = []
    for ms in (0, 25, 50, 75, 100, 125, 150, 175, 200, 225):
        pos, rot = t.frame(ms)
        check((pos,rot)==correction.commit(state, CLOCK+ms, level=True), 'commit result')
        check(t.seen==[(0x8827e4,pos,previous[1]),(0x882834,pos,rot)], 'update order')
        check(t.sprite_visits[-1]==(SPRITE,ACTOR+0x44,previous[0]), 'sprite order')
        frames.append(dict(ms=ms, position=pos, hpr=rot, scale=value(t.m.read(ACTOR+0x5c)),
                           actor_flags=t.m.read(ACTOR+0x40), intermediate_hpr=previous[1]))
        previous = pos,rot
    return dict(scope='Synthetic CLIENT slot 23. Fixed target, correction on, advancement off. '
                      'EE observations up to UpdateActor. Coordinates chosen near room 206.',
                hashes=t.hashes, record_hex=record.hex(), start_tick=CLOCK,
                period=t.period, steps=t.m.steps, distinct_pcs=len(t.m.visited), frames=frames)


if __name__ == '__main__':
    data = report()
    path = OUT/'actor_motion.json'
    result = (json.dumps(data, indent=2)+'\n').encode()
    if '--write' in sys.argv and not path.exists():
        path.write_bytes(result)
    check(result == path.read_bytes(), 'motion report changed')
    print(data['steps'], 'EE steps,', len(data['frames']), 'frames')

