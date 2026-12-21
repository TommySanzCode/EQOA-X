"""VIWalkControl inputs and Process reconstruction using tools.movement for contacts."""
from dataclasses import dataclass, replace
import math

from tools.actor_motion import ACTOR, CLOCK, SCENE, SPRITE, ZERO, add, bits, check, difference, f, scaled, value
from tools.actor_motion_walk import integrate
from tools.map_systems import Evidence
from tools.movement import CENTER, ContactWalk, WALK, UP, cross, dot, length, move, normalize, shift, vec

PI = f(math.pi)
LIMIT = value(0x3fc7c82d)
RUN = f(8.833330154418945)


def directions(angles):
    h, p, _ = angles
    flat = f(math.sin(h)), -0., f(math.cos(h))
    side = normalize(cross(flat, UP))
    c = f(math.cos(p))
    forward = f(flat[0]*c), -f(math.sin(p)), f(flat[2]*c)
    return flat, side, forward, cross(forward, side)


def gain(speed, damping):
    """008a3d88 solves the damped velocity recurrence for a 32 ms step."""
    seconds = f(32*f(.001))
    scale = f(math.pow(f(damping), seconds))
    return f(f(speed-f(speed*scale))/f(scale*seconds))


GAINS = (gain(3., .02), gain(RUN, .02), gain(PI/2, .01), gain(PI/4, .01), gain(3., .02))


@dataclass(frozen=True)
class State:
    position: tuple = ZERO
    angles: tuple = ZERO
    velocity: tuple = ZERO
    spin: tuple = ZERO
    acceleration: tuple = ZERO
    torque: tuple = ZERO
    flags: int = 0
    floor: float = 0.
    locomotion: int = 0
    offset: float = 0.
    normal: tuple = ZERO
    target: float = 0.

    def rounded(self):
        return State(*map(vec, (self.position, self.angles, self.velocity, self.spin,
                                self.acceleration, self.torque)), self.flags, f(self.floor),
                     self.locomotion, f(self.offset), vec(self.normal), f(self.target))


@dataclass(frozen=True)
class Input:
    forward: float = 0.
    side: float = 0.
    run: bool = False
    turn: float = 0.
    pitch: float = 0.


def apply_inputs(state, cmd):
    """Walk or Run, TurnLeft, then PitchDown."""
    def clamp(x):
        return max(-1., min(1., f(x)))

    a, torque = state.acceleration, state.torque
    flags = state.flags
    walk, run, yaw, pitch, dive = GAINS
    if flags & 0x18ff:
        v = clamp(cmd.forward), clamp(cmd.side), 0.
        x, z, _ = normalize(v) if length(v) > 1. else v
        flat, side, forward, _ = directions(state.angles)
        fast = cmd.run and f(cmd.forward) > f(.7)
        slow = flags & (0x1800 if flags & 0x18fc else 0x2000)
        a = add(a, scaled(forward if flags & 0x18fc else flat,
                          f((run if fast and not slow else walk)*x)))
        a = add(a, scaled(side, f((run if fast else walk)*z)))
    torque = add(torque, (f(yaw*clamp(cmd.turn)), 0., 0.))
    if flags & 0x10a8:
        a = shift(a, f(-dive*max(0., clamp(cmd.pitch))))
    else:
        torque = shift(torque, f(pitch*clamp(cmd.pitch)))
    return replace(state, acceleration=a, torque=torque)


def rotate(s, dt):
    """Angular half of UpdatePhysics, then AutoPitch."""
    damp = f(math.pow(f(.01), dt))
    a = add(s.angles, scaled(s.torque, f(f(dt*dt)*damp)))
    h, p, _ = add(a, scaled(s.spin, f(dt*damp)))
    omega = scaled(add(s.spin, scaled(s.torque, dt)), damp)
    torque = s.torque
    if s.flags & 0x100:
        t = s.target
        if f(t-h) > PI:
            t = f(t-2*PI)
        elif f(t-h) < -PI:
            t = f(t+2*PI)
        if (torque[0] > 0. and h > t) or (torque[0] < 0. and h < t):
            h = s.target
            torque = (0., *torque[1:])
            omega = (0., *omega[1:])
    h = f(math.fmod(h, 2*PI))
    old = s.angles[1]
    if s.flags & 0x10a8:
        p = old
        goal = f(-.08726646)
    elif s.flags & 0x854:
        p = goal = max(-LIMIT, min(LIMIT, p))
    else:
        if (p < -LIMIT and p < old) or (p > LIMIT and p > old):
            p = old
        goal = max(-LIMIT, min(LIMIT, p))
    diff, rate = f(goal-p), f(f(.5235987901687622)*dt)
    if diff < 0.:
        # 008a3be8 tests rate <= diff, not -rate <= diff.
        p = goal if rate <= diff else f(old-rate)
    else:
        p = goal if diff <= rate else f(old+rate)
    return (h, p, 0.), omega, torque


def locomotion(s, delta, dt, last):
    """008a3478 selects a numeric sprite state from actual movement."""
    flat, side, _, _ = directions(s.angles)
    ahead, lateral = f(dot(delta, flat)/dt), f(dot(delta, side)/dt)
    yaw, pitch, _ = s.spin
    if s.flags & 0x18fc:
        active = max(abs(yaw), abs(pitch)) > PI/8 or ahead > .5 or abs(lateral) > .5
        return 12 if active else 13
    if not s.flags & 1:
        return 6
    if ahead > f(3+f(f(RUN-3)*f(.1))):
        return 3
    threshold = f(abs(ahead)*1.5) if last in (1, 2) else abs(ahead)
    if abs(lateral) > max(.5, threshold):
        return 11 if lateral > 0 else 10
    if abs(ahead) > .5:
        return 1 if ahead > 0 else 2
    if abs(yaw) > PI/4:
        return 4 if yaw > 0 else 5
    return 0


def process(initial, elapsed, sweep, *, cmd=None, remote=False, samples=(0, 0, 0, 0),
            env_fraction=None):
    """Frame outcome, landing mask and all pre-ClearForces states."""
    s = initial.rounded()
    if cmd is not None:
        s = apply_inputs(s, cmd)
    remaining = min(elapsed, 200)
    history = []
    while remaining > 0:
        ms = min(remaining, 200 if remote else 32)
        remaining -= ms
        dt = f(ms*f(.001))
        pos, vel = integrate(s.position, s.velocity, s.acceleration, ms, s.flags)
        angles, spin, torque = rotate(s, dt)
        offset = math.copysign(min(f(.6), max(0., f(abs(s.offset)-f(6.*dt)))), s.offset)
        r = move(s.position, pos, sweep, remote=remote, flags=s.flags, velocity=vel,
                 acceleration=s.acceleration, previous_floor=s.floor, offset=offset,
                 samples=samples, env_fraction=env_fraction)
        next_state = State(r.position, angles, r.velocity, spin, r.acceleration, torque,
                           r.flags, r.floor, 0, r.offset, r.normal, s.target)
        code = locomotion(next_state, difference(r.position, s.position), dt, s.locomotion)
        s = replace(next_state, locomotion=code)
        history.append(s)
    landed = not (initial.flags & 1) and s.flags & 1 and not ((s.flags | initial.flags) & 0x854)
    if not remote:
        s = replace(s, acceleration=ZERO, torque=ZERO)
    return s, 16 if landed else 0, history


def sprite_commands(state, landing, scale, dual):
    animation = 7 if landing & 16 else state.locomotion
    y = f(CENTER*f(scale))
    surface = state.flags & 0x10a8
    pitch = state.angles[1] if not surface and state.flags & 0x854 else 0.
    offset = f(CENTER-y) if surface else 0.
    return ([(animation, layer) for layer in range(2 if dual else 1)],
            ((0., y, 0.), (0., pitch, 0.), 1., (0., offset, 0.), 400))


class StepWalk(ContactWalk):
    def __init__(self):
        super().__init__()
        e = Evidence()
        for entry in (0x8a1280, 0x8a1450, 0x8a1d68, 0x8a1e50, 0x8a3eb0, 0x8a49a0,
                      0x8a3f00, 0x8a21b0, 0x83dda0):
            self.m.words.update({pc:e.read(pc) for pc in e.body(entry)})
        self.m.watch[0x8a11c0] = lambda r: self.history.append(self.read())
        del self.m.hooks[0x8a21b0], self.m.hooks[0x83dda0]

    def check_floor_filter(self, kind):
        self.setup()
        self.m.store(SPRITE+0x34, kind)
        self.m.store(ACTOR+0x60, 0)
        result = self.m.run(0x8a3f00, WALK+0x200, SCENE, ACTOR)
        check(result == int(kind == 5), 'floor filter')
        return result

    def compare_sprite(self, state, landing, scale, dual, replies=(1, 1)):
        """Compare UpdateSprite and SetLocomotion through their two callee boundaries."""
        calls, blends = [], []
        m = self.m

        def animate(r):
            check((r[4],r[7]) == (SPRITE, SCENE), 'animation receiver')
            calls.append((r[5], r[6]))
            r[2] = replies[r[6]]

        def blend(r):
            check((r[4],r[9]) == (SPRITE, SCENE), 'blend receiver')
            blends.append((self.vec(r[5]), self.vec(r[6]), value(m.f[12]), self.vec(r[7]), r[8]))
            r[2] = 0

        m.hooks.update({0x83f078:animate, 0x863780:blend})
        self.setup()
        m.store(WALK+0x118, landing)
        m.store(WALK+0x188, state.locomotion)
        m.store(WALK+0xf8, state.flags)
        m.store(WALK+0xc0, bits(state.angles[1]))
        m.store(SPRITE+0xd0, bits(scale))
        m.store(SPRITE+0x194, int(dual))
        m.store(SPRITE+0x11e8, 3)
        m.store(SPRITE+0x11ec, 8)
        check(m.run(0x8a21b0, WALK, SPRITE, SCENE) == 0, 'UpdateSprite')
        expected, transform = sprite_commands(state.rounded(), landing, scale, dual)
        check(calls == expected and blends == [transform], 'sprite requests')
        check(m.read(SPRITE+0x11e8) == (8 if replies[0] else 3), 'last change')
        check(m.read(SPRITE+0x11ec) == (8 if dual and replies[1] < 0 else 9), 'counter')
        return calls, blends[0]

    def read(self):
        def word(i):
            return self.m.read(WALK+i)
        return State(*(self.vec(WALK+i) for i in range(0xb0, 0xf8, 12)), word(0xf8),
                     value(word(0xfc)), word(0x100), value(word(0x104)), self.vec(WALK+0x10c),
                     value(word(0x108)))

    def compare_process(self, initial, elapsed, sweep, *, cmd=None, remote=False,
                        samples=(0, 0, 0, 0), env_fraction=None):
        self.setup()
        self.history = []
        self.environment.clear()
        self.sweep, self.env_fraction, self.responses = sweep, env_fraction, samples
        s = initial.rounded()
        m = self.m
        m.store(SCENE+0x480, CLOCK+elapsed, 8)
        m.store(WALK+0xa8, CLOCK, 8)
        vectors = (s.position, s.angles, s.velocity, s.spin, s.acceleration, s.torque)
        for i, v in enumerate(vectors):
            self.put(WALK+0xb0+i*12, v)
        for i, x in enumerate((s.flags, bits(s.floor), s.locomotion, bits(s.offset), bits(s.target))):
            m.store(WALK+0xf8+i*4, x)
        self.put(WALK+0x10c, s.normal)
        m.run(0x8a49a0, WALK+0x130, WALK+0xa8)
        m.run(0x8a3d88, WALK)
        check(tuple(value(m.read(WALK+i)) for i in range(0x11c, 0x130, 4)) == GAINS, 'gains')
        if cmd is not None:
            m.run(0x8a1450 if cmd.run else 0x8a1280, WALK,
                  floats={12:bits(cmd.forward), 13:bits(cmd.side)})
            m.run(0x8a1d68, WALK, floats={12:bits(cmd.turn)})
            m.run(0x8a1e50, WALK, floats={12:bits(cmd.pitch)})
            check(self.read() == apply_inputs(s, cmd), f'input {self.read()} vs {apply_inputs(s,cmd)}')
        check(m.run(0x8a10b8, WALK, int(remote), SCENE) == 0, 'Process')
        check(m.read(WALK+0x130, 8) == CLOCK + max(0, elapsed), 'timestamp')
        queries = []

        def probe(*args):
            queries.append(args)
            return sweep(*args)

        expected, landing, history = process(initial, elapsed, probe, cmd=cmd, remote=remote,
                                             samples=samples, env_fraction=env_fraction)
        actual = self.read()
        check(actual == expected, f'EE {actual} vs {expected}')
        check(m.read(WALK+0x118) == landing, 'landing state')
        check(self.contacts == queries, 'sphere arguments')
        check(self.history[-len(history):] == history if history else not self.history, 'substeps')
        if history:
            dirs = tuple(self.vec(WALK+i) for i in range(0x74, 0xa4, 12))
            check(dirs == directions(actual.angles), 'directions')
        m.run(0x8a3eb0, WALK+0x200, WALK+0xa8)
        check(self.vec(WALK+0x200) == shift(expected.position, expected.offset), 'smooth location')
        return expected, landing, history
