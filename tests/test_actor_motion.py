"""Offline CLIENT movement and placement comparisons with supplied scene inputs."""
import itertools
import json
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.actor_motion import (ACTOR, CLOCK, CLIENT, ENTITY, HPR, INITIAL, OUT, ZERO,
                                Correction, CreatureUpdate, creature, extrapolate, f,
                                report, value, wrap)
from tools.actor_motion_walk import WalkTrace, environment_bits, free_move, integrate


class Motion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trace = WalkTrace()

    @classmethod
    def tearDownClass(cls):
        m = cls.trace.m
        print('Actor motion:', m.steps, 'EE steps,', len(m.visited), 'addresses')

    def setUp(self):
        self.t = self.trace
        self.t.hit = None
        self.t.failure = False
        self.t.environment.clear()
        self.t.responses = (0,0,0,0)

    def test_report(self):
        self.assertEqual(json.loads(json.dumps(report())),
                         json.loads((OUT/'actor_motion.json').read_bytes()))

    def test_correction_all_slots(self):
        t = self.t
        for slot in range(24):
            for same, hidden in itertools.product((False,True),repeat=2):
                record = creature(hidden=hidden)
                model = CreatureUpdate.read(record)
                t.setup(slot, prior=model.vectors[:3] if same else ZERO)
                previous = t.vec(ACTOR+0x44), t.vec(ACTOR+0x50)
                t.receive(record)
                state = model.position, tuple(map(f,model.angles))
                offset = Correction.receive(previous,state,CLOCK,t.period,same_velocity=same)
                self.assertEqual(offset,t.correction())
                self.assertEqual(t.m.read(ACTOR+0x40), 0xb4+hidden)
                self.assertFalse(t.seen)
                for ms in (-50,0,1,99,100,199,200,201):
                    pos,hpr = t.frame(ms)
                    self.assertEqual((pos,hpr),offset.commit(state,CLOCK+ms,level=True))
                    self.assertEqual(t.seen,[(0x8827e4,pos,previous[1]),(0x882834,pos,hpr)])
                    previous = pos,hpr
                self.assertEqual(t.frame(0,smooth=False),(state[0],(state[1][0],0.,0.)))

    def test_angular_wrap(self):
        t = self.t
        pi = value(0x40490fdb)
        for x in (-7*pi,-pi,-1.,0.,pi,7*pi):
            t.put(ENTITY,(x,x,x))
            t.m.run(0x512048,ENTITY)
            self.assertEqual(t.vec(ENTITY),(wrap(f(x)),)*3)

    def test_local_missing_base_and_failure(self):
        t = self.t
        t.setup(local=True)
        t.put(CLIENT+0x6f08,(17.,1.,80.))
        t.put(CLIENT+0x6f14,(.5,.25,0.))
        t.receive(creature())
        self.assertEqual([a for a,p,h in t.seen],[0x8827e4,0x882834])
        self.assertEqual(t.frame(50),((17.,1.,80.),(.5,.25,0.)))
        self.assertEqual(t.seen,[])
        t.setup(absent=True)
        t.receive(creature())
        self.assertEqual(t.correction(),Correction(ZERO,ZERO,CLOCK+200,200))
        t.frame(50)
        self.assertEqual(t.seen,[])
        t.setup(kind=0x81)
        t.receive(creature()[:34])
        t.failure=True
        self.assertEqual(t.frame(100),t.correction().commit((t.vec(ENTITY+0x40),t.vec(ENTITY)),CLOCK+100))
        self.assertNotEqual(t.seen[-1][2][1],0.)
        self.assertEqual([a for a,p,h in t.seen],[0x8827e4,0x882834])

    def test_extrapolation_sweep(self):
        t = self.t
        for hit,dt in itertools.product((None,.25,.5,.75),(0,25,100,250)):
            t.setup()
            t.hit=hit
            data = creature(False,velocity=(40,-2,3))
            model=CreatureUpdate.read(data)
            t.receive(data)
            initial = extrapolate(model.position,ZERO,0,hit)
            state = initial,(f(model.angles[0]),0.,0.)
            self.assertEqual(t.vec(ENTITY+0x40),initial)
            offsets=Correction.receive((INITIAL,tuple(map(f,HPR))),state,CLOCK,t.period)
            self.assertEqual(offsets,t.correction())
            result=t.frame(dt,advance=True)
            now = extrapolate(initial,model.vectors[:3],dt,hit)
            self.assertEqual(t.vec(ENTITY+0x40),now)
            self.assertEqual(result,offsets.commit((now,state[1]),CLOCK+dt))
            self.assertEqual(len(t.contacts),2)
            self.assertEqual(t.contacts[0],((5438.,43.5,5293.),(5438.,40.5,5293.),f(.1)))
            self.assertEqual(t.m.read(ENTITY+0x2a0,8),CLOCK+dt)

    def test_walk_process(self):
        t = self.t
        for flags,dt in itertools.product((0,1,4,8,0x800,0x1000),(0,1,32,99,199,200,201,550)):
            t.setup()
            data = bytearray(creature(velocity=(8,3,4),flags=flags))
            struct.pack_into('<3b',data,39,-4,2,1)
            model = CreatureUpdate.read(data)
            t.receive(data)
            p = model.position
            if flags & 1:
                p = (p[0],f(f(p[1]+f(1.2))-f(1.8)),p[2])
            self.assertEqual(t.vec(ENTITY+0x1b0),p)
            result = t.frame(dt,advance=True)
            self.assertEqual(t.steps,[f(min(dt,200)*f(.001))] if dt else [])
            p,v=integrate(p,model.vectors[:3],model.vectors[6:9],dt,flags)
            if dt:
                p,v,ground=free_move(p,v,flags)
                self.assertEqual(t.m.read(ENTITY+0x170)&1,ground)
            self.assertEqual(t.vec(ENTITY+0x1b0),p,(flags,dt))
            self.assertEqual(t.vec(ENTITY+0x1c8),v,(flags,dt))
            self.assertEqual(t.m.read(ENTITY+0x1a8,8),CLOCK+dt)
            self.assertEqual(result,t.correction().commit(
                (p,(f(model.angles[0]),0.,0.)),CLOCK+dt,level=True))

    def test_environment(self):
        t = self.t
        for i in range(16):
            t.setup()
            t.environment.clear()
            t.responses=(i,i^15,i,15-i)
            t.receive(creature())
            t.frame(50,advance=True)
            self.assertEqual(t.m.read(ENTITY+0x170)&0x38fc,environment_bits(*t.responses))
            self.assertEqual(len(t.environment),4)
            self.assertGreater(t.environment[1][1], t.environment[0][1])
            self.assertLess(t.environment[2][1], t.environment[0][1])
            self.assertEqual(t.environment[-1],t.vec(ENTITY+0x40))


if __name__=='__main__':
    unittest.main()

