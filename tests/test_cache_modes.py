"""Linked format-0 texture uploads and synthetic material state."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.cache_modes import Evidence, FourBitCache, FIRST, PAGE, run, textures, dual_pass


class CacheModes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = Evidence()
        cls.images = textures()

    def test_four_bit_sources_and_reservations(self):
        self.assertEqual([(t.key,t.width,t.height,t.image_bytes) for t in self.images],
                         [(0xa431efee,128,128,8192),(0xb516cf30,256,64,16384)])
        m = FourBitCache(self.e,self.images,4)
        self.assertTrue({0x851118,0x851178,0x85a2f8,0x85a360} <= m.visited)
        report = run(self.e,self.images,4)
        self.assertEqual([s['sent'] for s in report['calls']], [288,0,288,0,0,0])
        for call in report['calls']:
            i = call['slot']
            self.assertEqual(call['palette'],FIRST+256*i)
            self.assertEqual(call['image'],FIRST+PAGE*(i+1))
            self.assertEqual(call['generation'],1000+i)
        self.assertEqual(report['calls'][-1]['reserved'],25088)

    def test_stale_generation_and_dirty_state(self):
        m = FourBitCache(self.e,self.images,4)
        self.assertEqual(m.bind(0)['result'],1)
        self.assertFalse(m.bind(0)['set_pass'])
        for options in (dict(stale=True,flags=1), dict(dirty=True,flags=8,bias=0.5),
                        dict(stale=True,flags=9,bias=-0.5)):
            call = m.bind(0,**options)
            self.assertTrue(call['set_pass'])
            self.assertEqual((call['result'],call['sent'],call['generation']),(0,0,1000))

    def test_image_evictions_and_failed_reservations(self):
        report = run(self.e,self.images,3)
        self.assertEqual(report['downloads'],4)
        for s in report['calls']:
            self.assertEqual(s['resident'],[s['slot']])
            self.assertEqual(s['image'],FIRST+PAGE)
        calls = run(self.e,self.images,2)['calls']
        self.assertEqual([s['result'] for s in calls],[1,-1,-1,-1,1])
        self.assertEqual([s['reserved'] for s in calls],[8448,256,512,768,9216])
        self.assertTrue(all(not s['resident'] and not s['sent'] for s in calls[1:4]))
        self.assertEqual(calls[-1]['palette'],FIRST+768)

    def test_two_pass_submit_and_reuse(self):
        for pages, status, sent, resident in [(4,0,[656,16],[0,1]),(3,0,[656,592],[1]),
                                             (2,-1,[288,288],[])]:
            with self.subTest(pages=pages):
                calls = dual_pass(self.e,self.images,pages)
                self.assertEqual([c['sent'] for c in calls],sent)
                self.assertTrue(all(c['status']==status and c['resident']==resident for c in calls))


if __name__ == '__main__':
    unittest.main()
