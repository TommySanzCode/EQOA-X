"""Original instruction comparisons for collision and the room 206 walkthrough."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.contact import Comparison, library, PROBE
from tools.contact_scene import SceneSweep, compare_scene, SCENE
from tools.contact_audit import TRI, FEET, seeded, triangle_cases
from tools.collision_geometry import room206
from tools.map_systems import OUT
from tools.movement_step import Input, State, StepWalk


class TestContact(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lib = cls.enterClassContext(library())
        geo = room206()
        cls.ee = SceneSweep(geo)
        cls.m = Comparison(lib,geo,cls.ee)

    def test_features_and_boundaries(self):
        out = triangle_cases(self.m)
        self.assertEqual(out['face']['fraction'],.375)
        self.assertEqual(out['face']['kind'],37)
        self.assertEqual(out['ray edge']['fraction'],.5)
        self.assertEqual(out['ray']['fraction'],.5)
        for label in ('tangent','back','on plane','end','ray end'):
            self.assertFalse(out[label]['changed'])
        for label in ('face overlap','edge overlap','vertex overlap'):
            self.assertEqual(out[label]['fraction'],0)
        for label in ('edge','corner'):
            self.assertEqual(out[label]['kind'],-1)
            self.assertGreater(out[label]['fraction'],.375)
            self.assertLess(out[label]['fraction'],.5)
        self.assertEqual(out['edge']['normal'][2],-.5)
        self.assertEqual(out['corner']['normal'][0],-.5)

    def test_equal_times_and_stale_kind(self):
        p = self.m.init((1,2,-.25),(1,-2,-.25),.5)
        under = TRI._replace(a=(0,-1,-1),b=(4,-1,-1),c=(0,-1,3))
        self.assertEqual(self.m.single(p,under),1)
        self.assertEqual(self.m.single(p,under._replace(kind=42)),0)
        self.assertEqual(self.m.single(p,TRI._replace(kind=12)),1)
        self.assertLess(p.fraction,.5)
        self.assertEqual(p.kind,37)
        self.assertEqual(self.m.single(p,TRI._replace(b=TRI.a)),0)

    def test_parallel_with_overlap(self):
        p = self.m.init((-1,.25,1),(1,.25,1),.5)
        self.assertTrue(self.m.single(p,TRI))
        self.assertEqual(p.kind,-1)
        self.assertLess(p.fraction,.5)

    def test_seeded_triangle_pairs_and_bounds(self):
        self.assertGreater(seeded(self.m,96)['updates'],0)

    def test_disc_floor_and_ledge(self):
        endpoints = (5434,80,5295),(5434,2,5295)
        for r,i in ((0,272),(.5,272),(.6,547)):
            raw = self.m.sweep(*endpoints,r)
            hit = compare_scene(self.m,*endpoints,r)
            self.assertEqual(raw.index,i)
            self.assertEqual(hit.fraction,raw.fraction)
            self.assertEqual(self.ee.route,[(0,206)])
            if i==272:
                self.assertAlmostEqual(80-78*hit.fraction-r,FEET[1],places=5)
            else:
                self.assertNotEqual(hit.normal,raw.normal)
                self.assertAlmostEqual(sum(x*x for x in hit.normal),1.,places=6)

    def test_scene_stamp_suppression_and_residency(self):
        a,b = (5434,26,5295),(5434,20,5295)
        room = self.ee.rooms[0,206]
        self.ee.store(room+0x24,self.ee.read(SCENE+0x544))
        self.ee.init(a,b,.6)
        self.assertFalse(self.ee.scene(.6))
        self.assertEqual(self.ee.route,[(0,206)])
        self.ee.store(room+0x1c,-1)
        try:
            self.ee.init(a,b,.6)
            self.assertFalse(self.ee.scene(.6))
            self.assertEqual(self.ee.read(PROBE+0x44),0x3f800000)
        finally:
            self.ee.store(room+0x1c,0)
        self.assertIsNotNone(compare_scene(self.m,a,b,.6))

    def test_sweep_into_wall_and_process(self):
        w = StepWalk()
        def sweep(a,b,r):
            h = compare_scene(self.m,a,b,r)
            return h[:2] if h else None
        move = w.compare(FEET,(5430,FEET[1],5295),sweep,flags=1)
        self.assertTrue(move.flags & 2)
        self.assertGreater(move.position[0],5430.9)
        self.assertGreater(move.position[2],5295.1)
        s,_,history = w.compare_process(State(position=FEET,flags=1,floor=FEET[1]),
                                        64,sweep,cmd=Input(forward=1,run=True))
        self.assertEqual(len(history),2)
        self.assertGreater(s.position[2],FEET[2])
        self.assertEqual(s.position[1],22.688499450683594)

    def test_saved_walking_series(self):
        doc = json.loads((OUT/'contact.json').read_bytes())
        trial = doc['walk']
        self.assertEqual(trial['scale'],1.)
        self.assertEqual(len(trial['frames']),8)
        self.assertEqual(trial['frames'][-1]['location'],[5434.,22.469749450683594,5307.03369140625])
        self.assertEqual(sum(len(row['substeps']) for row in trial['frames']),56)
        self.assertTrue(all([0,206,0] in row['links'] for row in trial['frames']))
        self.assertTrue(any(len(row['rooms'])<row['unclipped'] for row in doc['queries']))


if __name__=='__main__':
    unittest.main()
