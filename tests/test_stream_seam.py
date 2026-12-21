"""Linked room selection and motion on both sides of the world plane."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.map_systems import OUT
from tools.stream_seam import audit


class StreamingSeam(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = audit()
        cls.rows = cls.result['rows']

    def test_preserved_trace(self):
        self.assertEqual((OUT/'stream_seam.json').read_bytes(),
                         (json.dumps(self.result,indent=2)+'\n').encode())
        self.assertEqual(self.result['counts'],dict(flags=224,solid=189,substeps=56,lists=32))

    def test_delayed_second_terrain(self):
        self.assertEqual([r['slots'] for r in self.rows[:7]],
                         [[None,None]]*2+[[1,None]]*4+[[1,2]])
        self.assertFalse(self.rows[4]['ready'])
        self.assertEqual(self.rows[4]['events'],[('flush',0)])

    def test_crossings(self):
        west,east = (0,140),(1,376)
        self.assertEqual([r['links'] for r in self.rows if 'direction' in r],
                         [[west],[west,east],[east],[east],[east],[west,east],[west],[west]])
        self.assertTrue(all(r['flags']==0x401 for r in self.rows if 'direction' in r))

    def test_room_eviction_and_return(self):
        self.assertEqual(self.rows[11]['winner'],[0,140,1,.43499991297721863])
        self.assertEqual(self.rows[12]['winner'],[1,376,2,.4350000023841858])
        self.assertEqual(self.rows[15]['winner'],self.rows[11]['winner'])
        self.assertEqual(self.rows[-1]['slots'],[None,None])
        self.assertIsNone(self.rows[-1]['winner'])


if __name__=='__main__':
    unittest.main()
