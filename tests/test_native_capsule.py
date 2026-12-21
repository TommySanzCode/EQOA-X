"""Linked comparisons and C11 integration for type-5 collision."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.map_systems import OUT
from tools.native_capsule import Combined, library
from tools.native_capsule_audit import audit
from tools.scene_disc import load_world


class CapsuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = audit()

    def test_preserved_report(self):
        self.assertEqual((OUT/'native_capsule.json').read_bytes(),
                         (json.dumps(self.report,indent=2)+'\n').encode())
        self.assertEqual(self.report['key'],3694867533)
        self.assertEqual(self.report['counts']['casts'],261)
        self.assertEqual(self.report['counts']['repeated_visits'],8)

    def test_local_overlap_and_tangency(self):
        result = self.report['local']
        self.assertEqual(result['counts'],dict(miss=642,side=92,base=49,top=17))
        self.assertEqual(result['directed'],
                         ['miss','miss','side','miss','miss','miss','top','base','top','miss'])

    def test_transformed_normals_and_terrain(self):
        self.assertEqual(self.report['transformed']['counts'],
                         dict(side=18,top=9,base=4,miss=42,terrain=7))

    def test_nearest_and_first_equal(self):
        trials = self.report['nearest']
        self.assertEqual([r['winner'] for r in trials],[1,0,0,1,0,1])
        self.assertEqual(trials[4]['fraction'],trials[5]['fraction'])
        self.assertEqual(trials[4]['winner'],trials[4]['order'][0])

    def test_seam_order(self):
        first,reverse,excluded,floor,ray,blocked,inside,outside = self.report['seam']
        self.assertEqual(first['rooms'],[(0,206),(0,204)])
        self.assertEqual(first['rooms'],reverse['rooms'][::-1])
        self.assertEqual(first['calls'],reverse['calls'])
        self.assertEqual(first['calls'],['008a8b18','0088cb98','008407e0','008a5aa0','008a8b18'])
        self.assertEqual(excluded['calls'],['008a8b18','0088cb98','008a8b18'])
        self.assertEqual(floor['calls'],['008a8b18','008a3f00','008a8b18'])
        self.assertEqual(ray['calls'],['0088cb98','008a8d58','00840818'])
        self.assertEqual(blocked['calls'],[])
        self.assertFalse(blocked['stamped'])
        self.assertEqual(inside['calls'],outside['calls'])
        self.assertFalse(inside['stamped'])
        self.assertTrue(outside['stamped'])

    def test_native_controller(self):
        frames = self.report['walk']['frames']
        self.assertEqual([f['contacts'] for f in frames],[0,6,0,21,21,0])
        self.assertEqual(sum(f['steps'] for f in frames),42)
        self.assertEqual(sum(f['casts'] for f in frames),158)
        self.assertEqual(sum(f['samples'] for f in frames),168)
        leader,runner,blocked,passed = frames[-4:]
        self.assertEqual(runner['position'],blocked['position'])
        self.assertGreater(passed['position'][2],leader['position'][2])
        self.assertEqual([blocked['flags'],passed['flags']],[0x403,0x401])

    def test_shared_slot_does_not_merge_actors(self):
        # Controlled host case. The paired linked fixture uses distinct slots.
        with library() as lib:
            scene = Combined(lib,load_world())
            for i in range(2):
                scene.actors[i].slot = 7
                scene.place(i,(5434.,22.6875,5296.5))
            a,b = (5434.,23.8,5294.5),(5434.,23.8,5301.)
            first = scene.world.sweep(a,b,.6)
            self.assertEqual((first.reply.actor,first.slot),(0,7))
            scene.people.excluded = 0
            second = scene.world.sweep(a,b,.6)
            self.assertEqual((second.reply.actor,second.slot),(1,7))
            self.assertEqual(first.reply.fraction,second.reply.fraction)
            self.assertEqual(lib.eqoa_scene_remove(scene.scene,1),0)
            self.assertFalse(scene.world.sweep(a,b,.6).reply.hit)
            scene.people.excluded = -1
            self.assertEqual(scene.world.sweep(a,b,.6).reply.actor,0)


if __name__=='__main__':
    unittest.main()
