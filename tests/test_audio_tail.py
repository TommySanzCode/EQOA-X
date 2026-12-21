"""Disc-size regressions plus scripted NAX, priming and EE retry branches."""
from collections import Counter
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from audio_tail import CHUNK, OUT, inventory, simulate, segments


class AudioTailTests(unittest.TestCase):
    def test_early_end(self):
        for n,raw in [(0,0),(0x8000,-96256),(CHUNK-2048,0),(CHUNK-1,2047)]:
            for prior in (0,1):
                row = simulate('probe',prior*CHUNK+n)
                self.assertEqual(row['exit_store'],'07b8' if prior else '0760')
                self.assertEqual(row['raw'],raw)
                self.assertEqual(row['key_on'],0)
                self.assertEqual(row['submits'],0)
                self.assertEqual(row['read_requests'],prior+int(n>0))

    def test_next_address_and_ee_stop(self):
        for n in (2,3,4,65):
            for tail in (0,0x8000):
                size = n*CHUNK+tail
                running = simulate('probe',size)
                cleared = simulate('probe',size,hold=3,stop=True)
                self.assertEqual(running['positions'],n-1)
                self.assertEqual(cleared['positions'],n+2)
                self.assertEqual(cleared['submits'],n)
                self.assertEqual(cleared['read_requests'],n+int(tail>0))
                self.assertEqual((running['ee_retry'],cleared['ee_retry']),(1,0))

    def test_disc_sizes_and_references(self):
        rows = list(inventory())
        self.assertEqual(len(rows),107)
        short = [r for r in rows if r['tail']]
        self.assertEqual(Counter(r['tail'] for r in short),{32768:10,65536:10,98304:13})
        self.assertEqual({r['path'] for r in rows if not r['key_on']},
                         {'BGM/VO1/EE_1.BGM','BGM/VO1/EE_2.BGM','BGM/VO2/EEGG_4.BGM','BGM/VO2/TC1.BGM'})
        self.assertEqual(sum(r['key_on'] for r in short),30)
        self.assertTrue(all(r['path'].startswith(('BGM/VO1/','BGM/VO2/')) for r in short))
        self.assertTrue(all(not (r['literal'] or r['stream'] or r['battle_pattern']) for r in short))
        self.assertEqual(sum(r['stream'] for r in rows),260)
        self.assertEqual(sum(bool(r['stream']) for r in rows),25)

    def test_direct_calls_and_paths(self):
        data = segments((OUT/'Frontiers.elf').read_bytes())
        calls = {base+i for base,blob in data.items() for i in
                 range(0,len(blob)-3,4) if blob[i:i+4]==b'\xa2\xdc\x22\x0c'}
        self.assertEqual(calls,{0x4246e4,0x46d124,0x477efc,0x880bec,0x8baab8})
        support = data[0x800000]
        self.assertEqual(support[0x1076d8:0x1076df],b'Music\\\0')
        self.assertTrue(support.startswith(b'bgm\\battle%02d.bgm\0',0x108328))


if __name__=='__main__':
    unittest.main()
