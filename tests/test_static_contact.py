"""A single guest scene through room and static loading, casts, and release."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.static_contact import verify


class StaticContacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=verify()

    def test_room_state_machine(self):
        phases=self.report['stages']
        self.assertEqual([p['flags'] for p in phases],[1,9,25,57,57,1,3])
        self.assertEqual([p['links'] for p in phases],[0,14,14,14,31,0,0])
        self.assertEqual([p['queue'] for p in phases],[0,0,0,14,0,0,0])
        self.assertEqual([p['tickets'] for p in phases],[0,14,1,0,0,0,0])
        self.assertEqual(self.report['returned'],list(range(1,18)))

    def test_lighting_and_ownership(self):
        self.assertEqual(set(self.report['lighting']),{0,1,2,3,4,5,6,7,11,12})
        self.assertEqual(set(self.report['copies']),{0,1,2,4,7,12,13})
        self.assertEqual([b['triangles'] for b in self.report['buffers']],
                         [1096,34,46,0,0,0,23])
        phases=self.report['stages']
        self.assertEqual([p['sprites'] for p in phases],[1,1,24,24,24,1,0])
        self.assertEqual([p['lights'] for p in phases],[0,0,0,10,10,0,0])

    def test_contact_transition(self):
        self.assertEqual(self.report['baseline_casts'],28)
        self.assertEqual(self.report['actor_wins'],22)
        trace=self.report['transition']
        self.assertEqual([q['winner'] for q in trace['resident']],[0,3,None,8])
        self.assertTrue(all(q['winner'] is None for q in trace['mesh_only']))

    def test_competing_children(self):
        for row in self.report['controlled_child_substitution']['trials']:
            low,high,*pairs=row['fractions']
            self.assertGreater(low,high)
            self.assertEqual(pairs,[low,high,high])


if __name__=='__main__':
    unittest.main()
