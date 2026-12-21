"""Original VIWorld and VICSprite calls with controlled local positions and flags."""
from collections import Counter
from contextlib import ExitStack
import json
from pathlib import Path
import random
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools import contact, scene_compare
from tools.character_contact import CharacterScene, ZERO, SPRITE, FILTER, add, handle
from tools.character_contact_audit import OUT, report
from tools.pose_oracle import bits


class CharacterContactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        lib = stack.enter_context(contact.library())
        placement = stack.enter_context(scene_compare.library())
        cls.scene = CharacterScene(lib,placement)
        cls.data = report(cls.scene)

    @classmethod
    def tearDownClass(cls):
        print('Character contact', cls.scene.ee.steps, 'collision EE instructions',
              len(cls.scene.ee.visited), 'addresses')

    def test_report(self):
        self.assertEqual((json.dumps(self.data,indent=2)+'\n').encode(),
                         (OUT/'character_contact.json').read_bytes())
        self.assertEqual(self.data['key'],3694867533)
        self.assertTrue({0x841348,0x83d888,0x83dda0,0x83f078} <= self.scene.disc.ee.visited)
        self.assertTrue({0x8407e0,0x840818,0x8a5aa0,0x8a8408,0x8a8e80,0x8a90f0,
                         0x80c160,0x80c358,0x8a3f00,0x88cb98} <= self.scene.ee.visited)

    def test_filter_order(self):
        ray, sphere, own, four, sixteen, top, floor, tilted, restored = self.data['casts']
        self.assertEqual(ray['dispatch'], ['0088cb98','008a8d58','00840818'])
        self.assertEqual(sphere['dispatch'], ['008a8b18','0088cb98','008407e0','008a5aa0'])
        self.assertEqual(own['dispatch'], ['008a8b18','0088cb98'])
        for cast in (ray,own,four,sixteen):
            self.assertIsNone(cast['hit'])
        self.assertEqual(sphere['hit']['normal'], (0.,0.,-1.))
        self.assertAlmostEqual(sphere['hit']['fraction'],.18)
        self.assertNotEqual(sphere['hit']['normal'],tilted['hit']['normal'])
        self.assertEqual((top['part'],restored['part']),('top','side'))
        self.assertEqual(floor['hit']['index'],272)
        self.assertLess(top['hit']['fraction'],floor['hit']['fraction'])
        self.assertEqual(top['hit']['kind'],floor['hit']['kind'])

    def test_walking_and_death(self):
        frames = self.data['frames']
        self.assertEqual([x['character_hits'] for x in frames], [0,6,0,21,21,0])
        self.assertEqual([x['actor'] for x in frames],[0,1,0,1,1,1])
        alive,dead = frames[-2:]
        self.assertEqual(alive['start'],dead['start'])
        self.assertEqual(alive['command'],dead['command'])
        self.assertEqual(alive['result']['position'],alive['start'])
        self.assertAlmostEqual(frames[2]['result']['position'][2]-alive['start'][2],1.1,places=3)
        self.assertGreater(dead['result']['position'][2],frames[2]['result']['position'][2])
        self.assertEqual(self.data['counts']['queries'],158)

    def direct(self,a,b,r,best=1.):
        scene = self.scene
        p = scene.room.init(a,b,r)
        p.kind,p.fraction = 22,best
        scene.ee.store(contact.PROBE+0x44,bits(best))
        scene.ee.store(contact.PROBE+0x48,22)
        status = scene.ee.run(0x8a8408,contact.COLLIDE,contact.PROBE,SPRITE+0x1148)
        hit = scene.capsule.sweep(a,b,r,best)
        part = None
        if hit:
            p.fraction,p.normal[:],part = hit
        self.assertEqual(status,int(hit is not None))
        scene.room.verify(p,'local capsule')
        return part

    def test_interior_overlap_and_boundaries(self):
        self.assertIsNone(self.direct((.5,1.,0.),(-2.,1.,0.),.5))
        self.assertIsNone(self.direct((.7,1.,0.),(2.,1.,0.),.5))
        self.assertEqual(self.direct((.7,1.,0.),(0.,1.,0.),.5),'side')
        self.assertIsNone(self.direct((2.,1.,1.),(-2.,1.,1.),.5))
        self.assertIsNone(self.direct((2.,1.,0.),(0.,1.,0.),.5,.5))
        self.assertIsNone(self.direct(ZERO,ZERO,.5))
        self.assertEqual(self.direct((0.,4.,0.),ZERO,.5),'top')
        self.assertEqual(self.direct((0.,-2.,0.),ZERO,.5),'base')

    def test_local_random(self):
        rng = random.Random(281)
        hits = Counter()
        for _ in range(800):
            a = tuple(rng.uniform(-2.,3.) for _ in range(3))
            b = tuple(rng.uniform(-2.,3.) for _ in range(3))
            r = rng.choice([.6,.125,.001])
            t = rng.choice([0.,1.,1.,1.,.25,.75])
            hits[self.direct(a,b,r,t)] += 1
        self.assertEqual(hits, {None:642,'side':92,'base':49,'top':17})

    def test_nearest_and_equal_time(self):
        scene = self.scene
        a,b = (5434.,23.8,5294.5),(5434.,23.8,5301.)
        far,near = (5434.,22.6875,5299.),(5434.,22.6875,5296.5)
        for positions in ((far,near),(near,far),(near,near)):
            for index,p in enumerate(positions):
                scene.place(p,index=index)
            first = scene.rooms[0,206][0]
            expected = first if positions[0] == positions[1] else positions.index(near)
            part,hit = scene.compare(a,b,.6)
            self.assertEqual(part,'side')
            self.assertEqual(scene.ee.read(FILTER+4),handle(expected))
            self.assertEqual(scene.ee.read(FILTER+8),expected+1)
            self.assertAlmostEqual(hit.fraction,(2.-1.1)/6.5,places=6)
            scene.compare(a,b,.6,exclude=expected)
            self.assertEqual(scene.ee.read(FILTER+4),handle(1-expected))

    def test_world_random(self):
        rng = random.Random(70)
        hits = Counter()
        for angles,scale in [(ZERO,1.),((.3,.2,.1),1.15),((1.7,-.6,.4),.65),((.1,0.,0.),.8)]:
            self.scene.place((5434.,22.6875,5297.),angles,scale)
            for _ in range(20):
                def local():
                    return add((5434.,23.7,5297.),tuple(rng.uniform(-2.,2.) for _ in range(3)))
                part,_ = self.scene.compare(local(),local(),rng.choice([.2,.4,.6]),exclude=1)
                hits[part] += 1
        self.assertEqual(hits, {None:49,'side':18,'top':9,'base':4})


if __name__ == '__main__':
    unittest.main()
