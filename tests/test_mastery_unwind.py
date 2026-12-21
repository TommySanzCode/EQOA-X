"""Distinguish initial CLIENT image from a registered runtime."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_mastery_pool import summary
from tools.map_systems import Evidence
from tools.mastery_unwind import ExceptionTrace, frame_index


class Unwind(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e=Evidence()

    def test_unregistered_and_independent_catch(self):
        for ordinal in range(1,6):
            t=ExceptionTrace(self.e)
            rec=t.fail(summary(9),ordinal)
            self.assertEqual(t.sizes[-2:],[4,48])
            initial=(1<<(ordinal-1),list(range(0 if ordinal==1 else 1<<(ordinal-2))))
            self.assertEqual(t.rows(),initial)
            t.simulate_catch(rec)
            self.assertEqual(t.rows(),initial)

    def test_secondary_failure(self):
        for ordinal in range(1,6):
            for offset in (1,2):
                t=ExceptionTrace(self.e)
                self.assertIsNone(t.fail(summary(9),ordinal,offset))
                self.assertEqual(t.sizes[ordinal:],[4,48][:offset])
                self.assertEqual(4 in t.live.values(),offset==2)

    def test_frame_coverage(self):
        table=frame_index(self.e)
        self.assertEqual(len(table),127)
        def lookup(pc):
            return [entry for start,end,entry in table if start<=pc<end]
        self.assertEqual(lookup(0x51729c),[0x523a9c])
        self.assertEqual(lookup(0x515df8),[0x5231d4])
        self.assertEqual(lookup(0x515f18),[0x523270])
        self.assertEqual(lookup(0x444de8),[])
        self.assertEqual(lookup(0x4428c0),[])


if __name__=='__main__':
    unittest.main()
