"""Differential checks for VIWalkControl in ordinary finite binary32 inputs."""
import json
from pathlib import Path
from random import Random
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.actor_motion import OUT, ZERO
from tools.movement import normalize, vec, UP
from tools.movement_step import Input, State, StepWalk
from tools.movement_report import GROUND, LOW, RAMP, ROOM, WALL, planes, report


class MovementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = StepWalk()

    @classmethod
    def tearDownClass(cls):
        m = cls.t.m
        print('Movement tests:', m.steps, 'EE steps,', len(m.visited), 'addresses')

    def test_report(self):
        data = report()
        self.assertEqual((json.dumps(data, indent=2)+'\n').encode(),
                         (OUT/'movement.json').read_bytes())
        self.assertEqual([x['animation_requests'][0][0] for x in data['frames']], [7,3,10])

    def test_corner_slide_and_clearance(self):
        p = self.t.compare(ZERO, (2., 0., 1.), planes(GROUND,WALL), flags=1)
        self.assertEqual(p.flags, 0x403)
        self.assertTrue(.89 < p.position[0] < .9)
        self.assertTrue(.98 < p.position[2] < 1.)
        self.t.compare(ZERO, (2., 0., 2.), ROOM, flags=1)
        self.assertEqual(len(self.t.contacts), 5)
        p = self.t.compare(ZERO, (1.,0.,0.), LOW, flags=1)
        self.assertEqual(p.position, ZERO)
        p = self.t.compare(ZERO, (1.,0.,0.), LOW, flags=1, remote=True)
        self.assertEqual(p.position[0], 1.)
        self.assertEqual(len(self.t.contacts), 2)

    def test_ramp_angles_and_step_offset(self):
        up = self.t.compare(ZERO, (1.6,0.,0.), planes(RAMP), flags=1)
        self.assertLess(up.offset, -.4)
        flat = self.t.compare_angles(.2, 1, up.normal)
        self.assertEqual(flat[1:], (0., 0.))
        for normal in (up.normal, UP, (0.,.8,.6), (.6,.8,0.)):
            for h in (-3.,-1.,0.,1.,3.):
                self.t.compare_angles(h, up.flags, normal)
        down = self.t.compare((0.,.45,0.), (1.,.45,0.), planes(GROUND), flags=1)
        self.assertGreater(down.offset, .4)
        fall = self.t.compare((0.,.65,0.), (1.,.45,0.), planes(GROUND), flags=1)
        self.assertEqual(fall.flags, 0x400)
        # A miss can also snap when the rounded drop to the synthetic endpoint
        # is slightly less than the threshold. No terrain flag in this case.
        miss = self.t.compare((0.,.65,0.), (1.,.65,0.), planes(GROUND), flags=1)
        self.assertEqual(miss.flags, 1)

    def test_actor_floor_and_remote_skip(self):
        for i in range(9):
            self.assertEqual(self.t.check_floor_filter(i), i == 5)
        for dx, n, flags in ((.009,1,3),(.01,2,1),(.011,2,1)):
            def floor(a, b, radius):
                return (.5, UP, 12) if radius < .005 else None
            p = self.t.compare(ZERO, (dx,0.,0.), floor, flags=3, remote=True)
            self.assertEqual(p.flags, flags)
            self.assertEqual(len(self.t.contacts), n)

    def test_stuck_threshold(self):
        v = (1.,-2.,3.)
        for remote in (True,False):
            for time in (0.,.001,.0011):
                def barrier(a, b, r):
                    return (time, (-1.,0.,0.)) if r > .1 else None
                p = self.t.compare(ZERO, (1.,0.,0.), barrier, velocity=v,
                                   acceleration=v, remote=remote, previous_floor=5.)
                expected = (0.,-2.,0.) if time <= .001 else v
                self.assertEqual((p.velocity,p.acceleration), (expected,expected))

    def test_substeps_and_clear_forces(self):
        initial = State(flags=1, position=(0.,.001,0.))
        for remote in (False, True):
            for ms in (-1,0,1,32,33,199,200,201,500):
                s, _, history = self.t.compare_process(initial, ms, ROOM,
                    cmd=Input(1., .2, True), remote=remote)
                self.assertEqual(len(history), int(ms>0) if remote else
                                 (min(max(ms,0),200)+31)//32)
                self.assertEqual(s.acceleration == ZERO, not remote)

    def test_landing_and_sprite(self):
        state, mask, _ = self.t.compare_process(
            State(position=(0.,.08,0.),velocity=(0.,-2.,4.)), 96, ROOM)
        self.assertEqual(mask, 16)
        calls, _ = self.t.compare_sprite(state, mask, .75, True)
        self.assertEqual(calls, [(7,0),(7,1)])
        for flags in (0,1,4,8,12,0x800,0x1000):
            for reply in ((-1,-1),(0,0),(1,1)):
                for dual in (True,False):
                    self.t.compare_sprite(State(angles=(0.,.4,0.), flags=flags, locomotion=11),
                                          0, .75, dual, reply)

    def test_seeded_contacts(self):
        rng = Random(294)
        def v():
            return tuple(rng.uniform(-5,5) for _ in range(3))
        for i in range(96):
            normal = normalize(vec(v()))
            hit = rng.choice([None,0.,.0009,.001,.0011,.5,1.])
            def sweep(a,b,r):
                return None if hit is None else (hit,normal,i%2-1)
            self.t.compare(v(),v(),sweep,flags=rng.randrange(0x4000),remote=bool(i%2),
                           velocity=v(),acceleration=v(),previous_floor=v()[0],offset=v()[0],
                           samples=tuple(rng.randrange(16) for _ in range(4)),
                           env_fraction=rng.choice([None,.1,.5,.8]))

    def test_seeded_frames(self):
        rng = Random(19)
        def v():
            return tuple(rng.uniform(-2,2) for _ in range(3))
        for i in range(100):
            flags = rng.choice([0,1,3,4,8,16,32,0x100,0x800,0x2001,0x1000])
            state = State(position=(0,.01,0), angles=v(), flags=flags, velocity=v(),
                          spin=v(), torque=v(), offset=rng.uniform(-1,1))
            cmd = Input(*v()[:2], rng.randrange(2), *v()[:2])
            ms = rng.choice([0,1,32,33,64,198,201,500])
            samples = rng.choice([(0,0,0,0), (1,0,1,0)])
            self.t.compare_process(state,ms,planes(GROUND),cmd=cmd,remote=bool(i%2),samples=samples)


if __name__ == '__main__':
    unittest.main()
