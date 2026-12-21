"""Disc-backed proxy binding, room streaming and partial placement tests."""
import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.static_actor import Binding, outputs


class StaticActors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=outputs()

    def test_zone_index(self):
        r=self.report
        self.assertEqual((r['room_count'],r['populated'],r['placements'],r['distinct_keys']),
                         (1026,118,1397,57))

    def test_pending_is_idempotent(self):
        b=Binding()
        self.assertEqual(b.request(-1),-1)
        self.assertEqual(b.request(7),0)
        self.assertEqual(b.request(8),0)
        self.assertEqual(b.ticket,7)

    def test_room_stream(self):
        r=self.report['streamed']
        self.assertEqual(r['placed'],self.report['bulk']['placed'])
        self.assertEqual([room for _,room,_ in r['placed']],[10,10,24,10,14,10,14])
        self.assertEqual(r['refs'],[2,2,3])
        self.assertEqual(r['returned'],[1,2,3,4,5])
        self.assertEqual(r['requests'][-2],r['requests'][-1])

    def test_copy_and_partial_placement(self):
        direct,partial,streamed,retry=self.report['copy']
        self.assertEqual(direct['placed'],streamed['placed'])
        self.assertEqual(len(direct['placed']),8)
        for r in (partial,retry):
            self.assertEqual(r['status'],-1)
            self.assertEqual(r['placed'],[(0,151,0)])
        self.assertEqual((partial['flags'],partial['queue']),(12,0))
        self.assertEqual((retry['flags'],retry['queue']),(8,1))
        self.assertEqual(retry['retry'],direct['placed'][2:])
        self.assertEqual(retry['next_update'],direct['placed'])


if __name__=='__main__':
    unittest.main()
