"""Follow every disc UI descriptor into the linked dictionary and raster calls."""
from pathlib import Path
import sqlite3
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import frame_ee, ui_gap

UI, POS, DICT, NODES = 0x10000, 0x12000, 0x14000, 0x20000
PLAQUE, SHEET = 0x77a79c3c, 0xf8609d05
ROUTINES = (0x8c1410, 0x8c12c0, 0x8095c8, 0x809528, 0x808538, 0x8bf038,
            0x800618, 0x800810, 0x8011b0, 0x8c0408, 0x8c0660, 0x8c4b48,
            0x8c1618, 0x8c1728, 0x8c1958)


class Plaque(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        e = cls.e = ui_gap.UIEvidence()
        m = cls.m = frame_ee.FrameEE(e)
        m.words = {pc: e.read(pc) for a in ROUTINES for pc in e.body(a)}
        db = sqlite3.connect((ui_gap.OUT.parent/"assets/frontiers.sqlite").as_uri()+"?mode=ro", uri=True)
        try:
            cls.keys = [key for key, in db.execute(
                "SELECT DISTINCT resource_id FROM header_key WHERE kind=4096 ORDER BY resource_id")]
            cls.names = dict(db.execute("SELECT line,resource_id FROM ui_name WHERE source='DATA/TEXTURES.TXT'"))
        finally:
            db.close()
        raw = (ui_gap.DISC/'DATA/TEXTURES.TXT').read_bytes()
        m.mem[0x1000:0x1000+len(raw)] = raw[2:]+bytes(2)
        m.store(UI+0x18, 0x1000)
        m.store(UI+0x48, 0x15000)
        m.store(UI+0x50, DICT)
        m.store(POS, 15)
        m.store(POS+4, 37)
        m.hooks = {0x809378: lambda r: r.__setitem__(2, len(raw)//2-1),
                   0x8e0ad8: lambda r: r.__setitem__(2, 0x3000),
                   0x130b70: lambda r: m.store(r[4], 0, r[6])}
        if m.run(0x8c0660, UI+0x10):
            raise ValueError("texture table fixup failed")

    def setUp(self):
        m = self.m
        self.lookups, self.draws, self.labels = [], [], []
        def format_icon(r):
            dst, cap, fmt, name = r[4:8]
            self.assertEqual((cap, fmt), (512, 0x909460))
            basename = bytes(m.mem[name:m.mem.index(0, name)])
            text = self.e.literal(fmt).encode('ascii') % basename
            self.assertLess(len(text), cap)
            m.mem[dst:dst+len(text)+1] = text+b'\0'
            r[2] = len(text)
        def raster(r):
            self.assertEqual(r[4], 0x15000)
            vec = lambda p: (m.read(p), m.read(p+4))
            self.draws.append((r[5], r[6], vec(r[7]), vec(r[8]), vec(r[9]), r[10], m.f[12]))
            r[2] = -1  # test whether the original propagates this return value
        m.hooks = {0x809140: format_icon, 0x81d2c8: raster,
                   0x8c4078: lambda r: self.labels.append(tuple(r[6:8]))}
        m.watch[0x800618] = lambda r: self.lookups.append(r[5] & 0xffffffff)
        self.dictionary(self.keys)

    def dictionary(self, keys):
        # Stable synthetic guest handles. Only the keys come from the index.
        self.handles = {k: i+1 for i, k in enumerate(keys)}
        def build(lo, hi):
            if lo >= hi:
                return 0
            mid = (lo+hi)//2
            node = mid+1
            struct.pack_into('<5I', self.m.mem, NODES+node*28+8,
                             build(lo, mid), build(mid+1, hi), keys[mid], 1, node)
            return node
        self.m.store(DICT+8, NODES)
        self.m.store(DICT+12, build(0, len(keys)))

    def test_all_descriptors(self):
        self.assertEqual(len(self.keys), 3286)
        self.assertEqual(set(self.names.values())-set(self.keys), {PLAQUE})
        misses = []
        for i in range(252):
            _, line, x, y, w, h, blend, alpha, flags = struct.unpack_from(
                '<9I', self.m.mem, ui_gap.TABLE+i*36)
            key = self.names[line] if line else ui_gap.resource_hash(self.e.literal(0x909460) % '(null)')
            result = self.m.run(0x8c1410, UI, i, POS)
            self.assertEqual(self.lookups, [key], i)
            self.lookups.clear()
            if key not in self.handles:
                misses.append(i)
                self.assertEqual((result, self.draws), (0xffffffff, []))
            else:
                self.assertEqual(result, 0)
                self.assertEqual(self.draws, [(self.handles[key], flags, (15, 37), (x, y),
                                               (w, h), blend, alpha)], i)
                self.draws.clear()
        self.assertEqual(misses, [0, 0xa7])

    def test_bar(self):
        # Synthetic width, cap and tile. No matching Station page is known.
        for present in (False, True):
            if present:
                self.dictionary(sorted(self.keys+[PLAQUE]))
            result = self.m.run(0x8c1958, UI, 0x17000, 0x18000, POS, 0x94, 0xa7, 160, 3,
                                floats={12: 0x3f800000})
            self.assertEqual(result, 0)
            self.assertEqual(self.lookups, [SHEET, PLAQUE, SHEET])
            cap = self.handles[SHEET]
            expected = [(cap, 0, (15, 37), (326, 327), (24, 26), 3, 0x3f800000),
                        (cap, 1, (151, 37), (326, 327), (24, 26), 3, 0x3f800000)]
            if present:
                expected.insert(1, (self.handles[PLAQUE], 0, (39, 37), (0, 0),
                                    (112, 26), 3, 0x3f800000))
            self.assertEqual(self.draws, expected)
            self.assertEqual(self.labels, [(95, 47)])
            self.lookups.clear()
            self.draws.clear()
            self.labels.clear()


if __name__ == '__main__':
    unittest.main()
