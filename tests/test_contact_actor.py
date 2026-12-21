"""Disc static placements vs the scene's collision and filter dispatch."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.contact_actor import OUT, audit
from tools.contact_inspector import PAGE, build


class ContactActor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = audit()

    def test_report_and_filters(self):
        expected = json.loads((OUT/'contact_actor.json').read_bytes())
        self.assertEqual(json.loads(json.dumps(self.report)),expected)
        for actor in self.report['actors']:
            for i in (0,6):
                ordinary,ignored,flag4,flag16,floor,type5 = actor['casts'][i:i+6]
                self.assertEqual(ordinary['winner'],actor['ordinal'])
                self.assertEqual(ordinary['hit'],floor['hit'])
                self.assertLess(ordinary['hit']['fraction'],ignored['hit']['fraction'])
                for skipped in (flag4,flag16,type5):
                    self.assertIsNone(skipped['winner'])
                    self.assertEqual(skipped['hit'],ignored['hit'])

    def test_shared_mesh_rotations_and_ground(self):
        first,*others = self.report['actors']
        self.assertTrue(first['move']['result']['flags'] & 2)
        self.assertEqual(len({a['key'] for a in others}),1)
        self.assertEqual(len({a['casts'][0]['hit']['normal'] for a in others}),4)
        for a in others:
            motion = a['move']['result']
            self.assertEqual(motion['flags'],1)
            self.assertAlmostEqual(motion['position'][1]-a['placement'][1],.5173835754)
            self.assertEqual(motion['normal'],a['casts'][0]['hit']['normal'])

    def test_offline_inspector(self):
        page = build()
        self.assertEqual(PAGE.read_bytes(),page)
        self.assertNotIn(b'/*data*/null',page)
        self.assertNotIn(b'http:',page)
        self.assertNotIn(b'https:',page)

    def test_composite_actors_and_room_replay(self):
        from tools.contact_room import audit as replay
        result = replay()
        self.assertEqual(json.loads(json.dumps(result)),json.loads((OUT/'contact_room.json').read_bytes()))
        room, = [r for r in result['rooms'] if r['room']==206]
        self.assertEqual(room['actors'],list(range(14)))
        self.assertEqual(sum(c['winner'] is not None for c in result['casts']),22)
        self.assertEqual((result['substeps'],result['probes']),(56,185))


if __name__=='__main__':
    unittest.main()
