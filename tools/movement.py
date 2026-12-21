"""Inferred VIWalkControl contact response and differential harness for linked EE code.

This is a new implementation. Inputs are feet coordinates and a deterministic scene
query sweep(start, end, radius) -> None or (fraction, normal[, actor_index]).
Sphere queries use world-space centers. A missing actor index means static scenery.
"""
from dataclasses import dataclass
import math

from tools.actor_motion import ENTITY, SCENE, ZERO, add, bits, check, difference, f, scaled, value
from tools.actor_motion_walk import WalkTrace, environment_bits
from tools.map_systems import Evidence

UP = (0., 1., 0.)
HEIGHT, RADIUS, CENTER, PROBE, ENV = map(f, (1.8, .6, 1.2, .001, .1))
WALK = ENTITY + 0x78


def vec(v):
    x, y, z = v
    return f(x), f(y), f(z)


def dot(a, b):
    x, y, z = (f(x*y) for x, y in zip(a, b))
    return f(f(x+y)+z)


def length(v):
    return f(math.sqrt(dot(v, v)))


def normalize(v):
    n = length(v)
    return scaled(v, f(1./n)) if n else v


def reject(v, axis):
    return add(v, scaled(axis, -dot(v, axis)))


def cross(a, b):
    return tuple(f(f(a[i-2]*b[i-1])-f(a[i-1]*b[i-2])) for i in range(3))


def landscape(heading, flags, normal):
    """008a22e8 reads *previous* state fields +180, +194."""
    h = f(heading)
    if not flags & 0x400:
        return h, 0., 0.
    normal = vec(normal)
    right = normalize(cross(normal, (f(math.sin(h)), -0., f(math.cos(h)))))
    forward = cross(right, normal)

    def angle(y):
        return f(math.atan2(y, f(math.sqrt(f(1.-f(y*y))))))

    return h, -angle(forward[1]), angle(right[1])


def shift(p, dy):
    return p[0], f(p[1]+dy), p[2]


def point(a, b, t):
    return add(a, scaled(difference(b, a), t))


@dataclass(frozen=True)
class Ray:
    start: tuple
    end: tuple
    fraction: float = 1.
    normal: tuple = ZERO
    actor: int = -1

    def point(self):
        return point(self.start, self.end, self.fraction)

    def cast(self, sweep, radius):
        hit = sweep(self.start, self.end, radius)
        if hit is None:
            return self, False
        return Ray(self.start, self.end, f(hit[0]), vec(hit[1]),
                   hit[2] if len(hit) > 2 else -1), True

    def skitter(self, up, initial):
        """0083ca40. Even a failed skitter is followed by another query."""
        if self.fraction >= 1.:
            return self
        side = normalize(reject(self.normal, up))
        if side == ZERO:
            return self
        tangent = normalize(reject(initial, side))
        if tangent == ZERO:
            return self
        tangent = normalize(add(tangent, scaled(side, f(.01))))
        tangent = reject(tangent, up)
        scale = f(f(f(1.-self.fraction)*dot(tangent, initial)) *
                  length(difference(self.end, self.start)))
        if scale <= 0.:
            return self
        start = self.point()
        return Ray(start, add(start, scaled(tangent, scale)))


@dataclass(frozen=True)
class Movement:
    position: tuple
    velocity: tuple
    acceleration: tuple
    flags: int
    floor: float
    normal: tuple
    offset: float
    lower: tuple
    upper: tuple


def move(start, target, sweep, *, remote=False, flags=0, velocity=ZERO, acceleration=ZERO,
         previous_floor=None, offset=0., samples=(0, 0, 0, 0), env_fraction=None):
    """008a2a78 with constructor dimensions and a coherent previous state."""
    floor = f(start[1] if previous_floor is None else previous_floor)
    offset, prior = f(offset), flags
    velocity, acceleration = vec(velocity), vec(acceleration)
    start, target = shift(vec(start), CENTER), shift(vec(target), CENTER)
    if flags & 0x18fc and callable(env_fraction):
        env_fraction = env_fraction(shift(target, ENV), shift(target, -ENV))
    if flags & 0x18fc and env_fraction is not None:
        if f(env_fraction) > .5:
            target = point(shift(target, ENV), shift(target, -ENV), f(env_fraction))
        velocity = velocity[0], min(0., velocity[1]), velocity[2]
        acceleration = acceleration[0], min(0., acceleration[1]), acceleration[2]

    dx, _, dz = difference(target, start)
    if not remote or f(f(dx*dx)+f(dz*dz)) >= f(.0001):
        ray, hit = Ray(start, target).cast(sweep, RADIUS)
        if not hit:
            flags &= ~2
        else:
            flags |= 2
            up = UP if flags & 1 else ZERO
            stuck, total = True, ZERO
            # +38 persists through ray Precalc. Only the segment length is refreshed.
            direction = normalize(difference(target, start))
            for _ in range(1 if remote else 2):
                ray, hit = ray.skitter(up, direction).cast(sweep, RADIUS)
                if not hit:
                    stuck = False
                    break
                if ray.fraction > f(.001):
                    stuck = False
                else:
                    total = add(total, ray.normal)
            if stuck and not flags & 0x855:
                target = add(target, scaled(normalize(total), RADIUS))
                velocity = 0., velocity[1], 0.
                acceleration = 0., acceleration[1], 0.
                ray, _ = Ray(start, target).cast(sweep, RADIUS)
            target = ray.point()

    # CalcFit 008a3738
    flags &= ~0x400
    down, hit = Ray(target, shift(target, -HEIGHT)).cast(sweep, PROBE)
    lower = down.point() if hit else down.end
    if hit and down.actor == -1:
        flags |= 0x400
    upper = target[0], f(lower[1]+f(2*HEIGHT)), target[2]
    if not remote:
        ceiling, hit = Ray(target, upper).cast(sweep, PROBE)
        if hit:
            upper = ceiling.point()
    close = f(target[1]-lower[1]) < CENTER
    if f(upper[1]-lower[1]) < HEIGHT:
        target = start
    elif close or (not flags & 0x18fc and f(floor-lower[1]) < f(.6)):
        delta = f(lower[1]-floor)
        floor = lower[1]
        target = shift(lower, CENTER)
        flags |= 1
        velocity = velocity[0], 0., velocity[2]
        if prior & 1 and not prior & 0x18fc and down.normal[1] > f(.9):
            if (delta if close else -delta) > f(.3):
                offset = f(offset-delta)
    else:
        flags &= ~1
    if callable(samples):
        samples = tuple(samples(v) for v in (target, shift(target, ENV), shift(target, -ENV),
                                             shift(target, -CENTER)))
    flags = (flags & ~0x38fc) | environment_bits(*samples)
    return Movement(shift(target, -CENTER), velocity, acceleration, flags, floor,
                    down.normal, offset, lower, upper)


class ContactWalk(WalkTrace):
    """Execute the linked VIWalkControl using supplied scene answers only."""
    def __init__(self):
        super().__init__()
        e = Evidence()
        m = self.m
        for entry in (0x83ca40, 0x83cd68, 0x8a22e8, 0x84d438, 0x84d4b8):
            m.words.update({pc:e.read(pc) for pc in e.body(entry)})

        def collide(r):
            check(r[4] == SCENE, 'contact receiver')
            p = r[5]
            args = self.vec(p), self.vec(p+12), value(m.read(p+0x58))
            self.contacts.append(args)
            hit = self.sweep(*args)
            if hit is not None:
                m.store(p+0x44, bits(hit[0]))
                self.put(p+0x4c, hit[1])
                m.store(r[6]+4, hit[2] if len(hit) > 2 else -1)
            r[2] = int(hit is not None)

        def env_hit(r):
            if self.env_fraction is not None:
                m.store(r[5]+0x38, bits(self.env_fraction))
            r[2] = int(self.env_fraction is not None)

        def fit(r):
            self.fit = self.vec(r[29]+0xe0), self.vec(r[29]+0xf0)

        def atan2(r):
            m.f[0] = bits(math.atan2(value(m.f[12]), value(m.f[13])))

        m.watch[0x8a2f0c] = fit
        m.hooks.update({0x8814f8:collide, 0x881710:env_hit, 0x1270c0:atan2})

    def compare(self, start, target, sweep, *, remote=False, flags=0, velocity=ZERO,
                acceleration=ZERO, previous_floor=None, offset=0.,
                samples=(0, 0, 0, 0), env_fraction=None):
        self.setup()
        self.environment.clear()
        self.sweep, self.env_fraction, self.responses = sweep, env_fraction, samples
        m = self.m
        for off, v in ((0x138, start), (0xb0, target), (0xc8, velocity), (0xe0, acceleration)):
            self.put(WALK+off, v)
        for base in (0xf8, 0x180):
            m.store(WALK+base, flags)
            m.store(WALK+base+4, bits(start[1] if previous_floor is None else previous_floor))
        m.store(WALK+0x104, bits(offset))
        check(m.run(0x8a2a78, WALK, int(remote), SCENE) == 0, 'Move status')
        actual = Movement(self.vec(WALK+0xb0), self.vec(WALK+0xc8), self.vec(WALK+0xe0),
                          m.read(WALK+0xf8), value(m.read(WALK+0xfc)), self.vec(WALK+0x10c),
                          value(m.read(WALK+0x104)), *self.fit)
        queries = []

        def probe(*args):
            queries.append(args)
            return sweep(*args)

        expected = move(start, target, probe, remote=remote, flags=flags, velocity=velocity,
                        acceleration=acceleration, previous_floor=previous_floor, offset=offset,
                        samples=samples, env_fraction=env_fraction)
        check(self.contacts == queries, f'EE sweeps {self.contacts} vs {queries}')
        check(actual == expected, f'EE {actual} vs {expected}')
        return expected

    def compare_angles(self, heading, flags, normal):
        self.m.store(WALK+0x180, flags)
        self.put(WALK+0x194, normal)
        self.put(WALK+0xbc, (heading, 5., 7.))
        check(self.m.run(0x8a22e8, WALK, WALK+0xbc) == 0, 'CalcPitchRoll status')
        actual = self.vec(WALK+0xbc)
        expected = landscape(heading, flags, normal)
        check(actual == expected, f'EE angles {actual} vs {expected}')
        return expected
