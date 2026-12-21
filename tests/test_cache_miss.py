"""Actual EE texture allocation, DMA submission, reuse and eviction on room 206."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.cache_miss import (ColdRoom, Evidence, LAVA, FIRST, CACHE, CURSOR, BUFFER,
                              GENERATION, verify_cold, residents)


class ColdCache(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = Evidence()
        cls.data = LAVA.read_bytes()

    def test_first_and_second_draw(self):
        m = ColdRoom(self.evidence,self.data).load()
        result = verify_cold(m)
        self.assertEqual(result['uploads'],30)
        self.assertEqual(result['transfer_bytes'],3744)
        self.assertEqual(result['matched_indices'],179712)
        self.assertEqual(result['reserved'],251904)
        self.assertEqual(m.read(CURSOR)-BUFFER,3968)
        self.assertTrue({0x82af80,0x82b6e0,0x82b808,0x82b8f0,0x82d278,0x82c198,0x82c1f8,
                         0x82b280}.issubset(m.visited))
        old = m.read(CURSOR)
        original = m.packets()
        m.visited.clear()
        m.redraw()
        self.assertEqual(m.read(CURSOR)-old,160)
        self.assertEqual(m.packets(),original)
        self.assertEqual(m.read(CACHE+28),6)
        self.assertEqual(m.read(GENERATION),1006)
        self.assertIn(0x82abb8,m.visited)
        self.assertNotIn(0x82c198,m.visited)

    def test_eviction(self):
        m = ColdRoom(self.evidence,self.data,last=FIRST+0x38000).load()
        self.assertEqual(residents(m),[4,5,6])
        self.assertEqual(m.read(CACHE+28),6)
        self.assertEqual(m.read(CACHE+20),0x24c00)
        self.assertTrue({0x82bb10,0x82c0b8,0x81fb48,0x82d9f0}.issubset(m.visited))
        before = m.read(CURSOR)
        m.redraw()
        self.assertEqual(m.read(CURSOR)-before,3904)
        self.assertEqual(residents(m),[4,5,6])
        self.assertEqual(m.read(CACHE+28),12)
        self.assertEqual(m.read(GENERATION),1012)


if __name__=='__main__':
    unittest.main()

