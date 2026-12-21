"""Controller interactions with static actor removal in a loaded guest scene."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools import static_floor, physics_inspector
from tools.map_systems import OUT


class StaticFloor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        report = static_floor.audit()
        static_floor.save('static_floor',report)
        cls.cases = report['cases']

    def test_shared_sprite_distinct_owner(self):
        a,b = self.cases[8],self.cases[9]
        self.assertEqual(a['slot'],b['slot'])
        self.assertNotEqual(a['actor'],b['actor'])
        for i,case in self.cases.items():
            for step in case['before']:
                hits = [q for q in step['events'] if q.get('triangle')]
                self.assertEqual(len(hits),3)
                for hit in hits:
                    self.assertEqual(hit['hit'][3:],(case['slot'],case['actor']))
                    self.assertEqual(hit['triangle'][:2],('actor',i))

    def test_fall_after_unloading(self):
        case = self.cases[3]
        self.assertEqual([f['state']['flags'] for f in case['after']],
                         [0,0,0,0,0x400,0x401,0x401])
        self.assertEqual([f['landing'] for f in case['after']],[0,0,0,0,0,16,0])
        frames = case['before']+case['after']
        self.assertTrue(all(b['clock']-a['clock']==96 for a,b in zip(frames,frames[1:])))
        self.assertEqual(frames[-1]['events'][1]['triangle'],('room',206,755))

    def test_grounded_after_step_down(self):
        for j in (8,9):
            a,b = self.cases[j]['after']
            self.assertEqual(a['state']['flags'],0x401)
            self.assertEqual(a['landing'],0)
            self.assertAlmostEqual(a['state']['offset'],.13238412)
            self.assertEqual(b['state']['offset'],0.)
            self.assertEqual(a['events'][1]['triangle'],('room',206,735+j))

    def test_inspector_data(self):
        page = physics_inspector.build()
        self.assertEqual(page,(OUT/'physics.html').read_bytes())
        data,_ = json.JSONDecoder().raw_decode(page.split(b'const data=',1)[1].decode('utf8'))
        self.assertEqual(len(data['frames']),17)
        self.assertEqual(len(data['sites']),4)
        self.assertEqual(data['frames'][7]['resident'],[491,492])


if __name__=='__main__':
    unittest.main()
