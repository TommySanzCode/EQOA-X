"""Separate the host regression baseline from any later external comparison."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.compare_gif import compare, verify_baseline, SAMPLES


class RenderBaseline(unittest.TestCase):
    def test_fixed_baseline(self):
        self.assertEqual(verify_baseline(), 14)

    def test_packet_difference(self):
        stream = (SAMPLES/'path1.bin').read_bytes()
        self.assertEqual(compare(stream,stream)['packets'], 1620)
        # First state packet is 144 bytes. Skip tag, ST and RGBAQ.
        damaged = bytearray(stream)
        damaged[144+48+12] ^= 128
        diff = compare(stream,damaged)
        self.assertEqual((diff['packet'],diff['field'],diff['lane']), (1,'XYZF2[0]',3))
        self.assertEqual(compare(stream,stream[:20])['offset'],20)
        self.assertEqual(compare(stream,stream+b'x')['trailing_bytes'],1)
        with self.assertRaises(ValueError):
            compare(stream[:19],stream)


if __name__ == '__main__':
    unittest.main()
