"""Additional VIScene callback probes for the two tested remote-motion paths."""
import math

from tools.actor_motion import Trace, SCENE, bits, value, f, add, scaled, check
from tools.map_systems import Evidence

ROUTINES = (0x8a48f8,0x8a4ad8,0x8a2a78,0x8a3328,0x8a3738,0x8a39a0,
            0x816de8,0x816c28,0x816cd0,0x84d2c8,0x84d320,0x83ca20,0x83ca38)


def integrate(position, velocity, acceleration, elapsed, flags):
    """Single remote step under default acceleration with no terrain hit."""
    if elapsed <= 0:
        return position, velocity
    seconds = f(min(200,elapsed)*f(.001))
    friction = f(.02 if flags & 0x18fd else .8)
    damping = f(math.pow(friction, seconds))
    gravity = 0. if flags & 0x10a8 else -1. if flags & 0x18fc else f(-19.6)
    acceleration = add(acceleration,(0.,gravity,0.))
    p = add(position, scaled(acceleration,f(f(seconds*seconds)*damping)))
    p = add(p,scaled(velocity,f(seconds*damping)))
    v = scaled(add(velocity,scaled(acceleration,seconds)),damping)
    return p, v


def free_move(position, velocity, flags, previous_floor=0.):
    """Remote Move with no contact, default actor size and no obstruction."""
    height = f(1.2)
    center = f(position[1]+height)
    floor = f(center-f(1.8))
    ground = f(center-floor) < height or (
        not flags & 0x18fc and f(previous_floor-floor) < f(.6))
    if ground:
        center = f(floor+height)
        velocity = (velocity[0],0.,velocity[2])
    return (position[0],f(center-height),position[2]), velocity, ground


def environment_bits(center, above, below, feet):
    result = 0
    for source,dest in ((1,4),(4,16),(2,64),(8,2048)):
        if center & source:
            result |= dest
        if below & ~above & source:
            result |= dest*2
    return result | (0x2000 if feet & 8 else 0)


class WalkTrace(Trace):
    """Enable original Move, gravity startup, direction updates and floor queries."""
    def __init__(self):
        e = Evidence()
        super().__init__(e)
        m = self.m
        m.words.update({pc:e.read(pc) for a in ROUTINES for pc in e.body(a)})
        check(e.read(0x8a331c)==0x03e00008 and e.read(0x8a3320)==0x27bd0200,
              'Move return slot')
        m.words[0x8a3320] = e.read(0x8a3320)
        self.environment = []
        self.responses = (0,0,0,0)
        def env(r):
            check(r[4] == SCENE, 'environment receiver')
            r[2] = self.responses[len(self.environment)%4]
            self.environment.append(self.vec(r[5]))
        def unary(op):
            return lambda r: m.f.__setitem__(0, bits(op(value(m.f[12]))))
        for target in (0x8a3328,0x8a2a78):
            del m.hooks[target]
        m.hooks.update({0x880668:env, 0x881710:lambda r: r.__setitem__(2,0),
                        0x126470:unary(math.sin), 0x126368:unary(math.cos),
                        0x127830:unary(math.sqrt)})
        # Grant the constructor exactly six global words within the guest bytearray.
        original = m.store
        def globals_only(addr, x, n=4):
            if addr in (0x8ff4f8,0x8ff4fc,0x8ff500,0x8ff508,0x8ff50c,0x8ff510) and n==4:
                m.mem[addr:addr+4] = (x & 0xffffffff).to_bytes(4,'little')
            else:
                original(addr,x,n)
        m.store = globals_only
        try:
            m.run(0x8a4ad8)
        finally:
            m.store = original
        check(self.vec(0x8ff4f8)==(0.,f(-19.6),0.) and self.vec(0x8ff508)==(0.,-1.,0.),
              'gravity startup')

