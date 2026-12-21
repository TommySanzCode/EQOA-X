"""Bank list comparisons with synthetic, locally decoded CLIENT inputs only."""
from pathlib import Path
from random import Random
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.stream_indirect import BankTrace, Evidence, ROOTS, audit
from tools.character_stream import ARRAYS, Reader


def number(x):
    value = (x << 1) ^ (x >> 31)
    buf = bytearray()
    while value >= 128:
        buf.append(128 | (value & 127))
        value >>= 7
    return bytes(buf) + bytes([value])


def encoded(row):
    return b''.join(number(x) for x in row[:5]) + bytes([row[5]])


class SharedReader(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = Evidence()
        cls.steps, cls.pcs = 0, set()

    def setUp(self):
        self.t = BankTrace(self.e)

    def tearDown(self):
        type(self).steps += self.t.m.steps
        self.pcs.update(self.t.m.visited)
        for root in ROOTS:
            self.assertTrue(self.pcs.isdisjoint(self.e.body(root)))

    @classmethod
    def tearDownClass(cls):
        print(cls.steps, 'EE instructions,', len(cls.pcs), 'addresses')

    def test_references(self):
        self.assertEqual(audit(self.e), {
            '0x004f1b98':['0x004f1c8c'],
            '0x004f1ec8':['0x004057cc','0x004058d0','0x0040877c','0x004f1f8c']})
        self.assertEqual(self.t.table[4:7], (0x4054c8,0x4054dc,0x4054f0))

    def test_bulk_and_reinitialization(self):
        rows = [(i,-i-1,126+i,-42000,73000,i) for i in range(9)]
        data = number(len(rows)) + b''.join(map(encoded,rows))
        self.t.world(data)
        self.assertEqual(self.t.rows, rows)
        bids = next(x for x in ARRAYS if x.offset == 0xf8)
        self.assertEqual([tuple(d.values()) for d in Reader(data).array(bids)], rows)
        self.t.world(number(0))
        self.assertEqual(self.t.live, set())

    def test_duplicate_keys(self):
        first, second = (20,7,2,-3,5,4), (24,7,8,9,10,11)
        revised = (31,7,222,-8,9,255)
        self.t.world(number(0))
        for row in (first,second):
            self.t.update(b'\x84'+encoded(row))
        self.t.update(b'\x86'+encoded(revised))
        self.assertEqual(self.t.rows,[revised,second])
        self.t.update(b'\x85'+number(7))
        self.t.update(b'\x85'+number(99))
        self.t.update(b'\x86'+encoded((0,99,1,2,3,4)))
        self.assertEqual(self.t.rows,[second])

    def test_slot_reuse_and_growth(self):
        rng = Random(461)
        self.t.world(number(0))
        for i in range(72):
            key = rng.randrange(8)
            case = rng.choice((0x84,0x85,0x86))
            row = (i,key,rng.randrange(-2000000,2000000),-i,127*i,i)
            data = number(key) if case==0x85 else encoded(row)
            self.t.update(bytes([case])+data)
        self.assertTrue({0x405460,0x408528,0x408f98,0x405924}.issubset(self.t.m.visited))


if __name__ == '__main__':
    unittest.main()
