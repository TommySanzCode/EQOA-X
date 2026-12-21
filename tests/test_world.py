"""Local differential tests for world state consumers. No recorded traffic."""
import itertools
import json
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import world_index as index, world_state as state
from tools.frame_ee import signed
from tools.world_index import CLIENT, MASTERY

LOG = CLIENT + 0x2c6e0
COUNT = CLIENT + 0x2cee0
SOURCE, OUTPUT = 0x90000, 0x91000


class World(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = index.Evidence()
        cls.m = index.machine(cls.e)

    @classmethod
    def tearDownClass(cls):
        print(f"State tests reached {len(cls.m.visited)} linked PCs, {cls.m.steps} steps")

    def setUp(self):
        self.m.hooks.clear()
        self.m.mem[CLIENT:0x100000] = bytes(0x100000-CLIENT)

    def read_fixture(self, record):
        """Use actual CLIENT reads. Only the library memory copy is external."""
        m = self.m
        def copy(r):
            dst, src, length = r[4:7]
            self.assertTrue(OUTPUT <= src <= src+length <= OUTPUT+len(record))
            if length:
                m.store(dst, m.read(src, length), length)
            r[2] = dst
        m.hooks[0x1309bc] = copy
        m.store(SOURCE+4, OUTPUT)
        m.store(SOURCE+12, len(record))
        m.store(SOURCE+16, 0, 8)
        m.mem[OUTPUT:OUTPUT+len(record)] = record

    def test_dispatch_index(self):
        self.assertEqual(index.index(self.e),
                         json.loads((index.OUT / "world.json").read_text(encoding="utf8")))

    def test_default_dispatch(self):
        m = self.m
        calls = []
        for target in self.e.callees(0x41f298):
            m.hooks[target] = lambda r, dest=target: calls.append(dest)
        for key in range(256):
            expected = {0x40: 0x41f620, 0x42: 0x41f330, 0x43: 0x41f398}.get(key)
            if key < 24:
                expected = 0x41f838
            if 0x44 <= key < 0x6c:
                expected = 0x41f4c0
            m.run(0x41f298, CLIENT, key, SOURCE, 0)
            self.assertEqual(calls, [] if expected is None else [expected])
            calls.clear()

    def test_actor_lifetime(self):
        m = self.m
        calls = []

        def allocate(r):
            calls.append(("alloc", r[4]))
            r[2] = SOURCE

        def read(r):
            value = {0x41f914: 0, 0x41f928: 42, 0x41f93c: kind}[r[31]-8]
            m.store(r[5], value, r[6])

        m.hooks = {0x515d68: allocate, 0x503ba0: read,
                   0x130b70: lambda r: m.store(r[4], 0, r[6]),
                   0x8a0c30: lambda r: calls.append(("walk", r[4])),
                   0x8a0d90: lambda r: calls.append(("init", r[4]))}
        for target in (0x50e430, 0x510348, 0x50d928, 0x50fe20):
            m.hooks[target] = lambda r, dest=target: calls.append(
                (dest, r[4], r[5] if dest in (0x50d928, 0x50fe20) else r[31]-8))
        for slot, kind in itertools.product(range(24), (0x81, 0x82)):
            creature = kind == 0x82
            field = CLIENT+0x7500+slot*4
            m.store(CLIENT+0x71f8, -1)
            m.run(0x41f298, CLIENT, slot, OUTPUT, 6)
            self.assertEqual(calls, [])
            m.store(CLIENT+0x71f8, 17)
            m.store(CLIENT+0x7568, 0x123456789, 8)
            m.run(0x41f298, CLIENT, slot, OUTPUT, 6)
            self.assertEqual(m.read(field), SOURCE)
            self.assertEqual(m.read(SOURCE+12), 42)
            self.assertEqual(m.read(SOURCE+0x30), CLIENT+0x7590)
            self.assertEqual(m.read(SOURCE+0x34), CLIENT+0x6d00)
            self.assertEqual(m.read(SOURCE+0x54), 0x53ec80 if creature else 0x53f458)
            self.assertEqual(m.read(CLIENT+0x7440+slot*8, 8), 0x123456789+200)
            m.run(0x41f298, CLIENT, slot, OUTPUT, 0)
            self.assertEqual(m.read(field), 0)
            expected = [("alloc", 0x2c0 if creature else 0x58)]
            if creature:
                expected.extend([("walk", SOURCE+0x78), ("init", SOURCE+0x78)])
            expected.extend([(0x50e430 if creature else 0x510348, SOURCE, 0x41fa7c),
                             (0x50d928 if creature else 0x50fe20, SOURCE, 3)])
            self.assertEqual(calls, expected)
            calls.clear()

    def test_creature_scene_update(self):
        m = self.m
        scene, entity, actor = CLIENT+0x7590, 0x80000, 0xa0000
        time = 0x1122334455
        m.store(scene+0x480, time, 8)
        m.store(entity+0x30, scene)
        m.store(entity+0x38, -1)
        updated = []
        def update(r):
            updated.append((r[4], r[5], m.read(r[5]+0x5c)))
            r[2] = 0
        m.hooks[0x8878b8] = update
        m.hooks[0x8a3d88] = lambda r: None  # intermediate walk coefficients
        for flags, handle, scale, values in itertools.product(
                (0, 0x200, 0x7fff, 0x8000), (actor, -1), (1., 1.5),
                ((-0x800000, 0, 0x7fffff), (-1, 128, -1000), (12, 25, 90))):
            record = bytearray(156)
            record[:9] = b"".join(v.to_bytes(3, "big", signed=True) for v in values)
            record[9:11] = bytes((0x80, 0x7f))
            struct.pack_into("<f", record, 30, scale)
            record[34:44] = bytes((0, 127, 128, 1, 2, 254, 0, 189, 5, 3))
            record[52] = 4
            struct.pack_into("<I", record, 57, flags & 0x1ffc)
            record[135] = 1  # skip extrapolation
            struct.pack_into("<H", record, 140, flags)
            self.read_fixture(record)
            m.store(entity+0x24, handle)
            m.store(entity+0x1c, 0x3f800000)
            m.store(actor+0x5c, 0x3f800000)
            original = 0xb4 | int(flags == 0)
            m.store(actor+0x40, original)
            m.run(0x50e430, entity, SOURCE)
            model = state.CreatureUpdate.read(record)
            self.assertEqual((m.read(SOURCE+16), m.read(SOURCE+20)), (model.consumed, 0))
            self.assertEqual(model.consumed, len(record))
            for offset in (0x120, 0x1a8):
                at = entity + offset
                self.assertEqual(m.read(at, 8), time)
                data = struct.pack("<18f", *model.position, *model.angles, *model.vectors)
                self.assertEqual(m.mem[at+8:at+80], data)
                self.assertEqual(m.read(at+0x50), model.flags_248)
                self.assertEqual(m.read(at+0x58), model.flags_254)
            self.assertEqual(m.read(entity+0x2a0, 8), time)
            self.assertEqual(signed(m.read(entity+0xdc)), handle)
            self.assertEqual(m.read(actor+0x40), original if handle == -1 else model.visibility(original))
            self.assertEqual(updated, [(scene, actor, 0x3fc00000)]
                             if scale == 1.5 and handle != -1 else [])
            if handle != -1:
                self.assertEqual(m.run(0x50fe78, entity), actor+0x44)
            updated.clear()

    def test_quest(self):
        m, log = self.m, state.QuestLog()
        def compare():
            self.assertEqual(log.count, m.run(0x41a628, CLIENT))
            self.assertEqual(log.storage, m.mem[LOG:COUNT])
            for i in range(log.count + 1):
                row = log.read(i)
                status = m.run(0x41a640, CLIENT, i, OUTPUT)
                self.assertEqual(status, 0xffffffff if row is None else 0)
                if row is not None:
                    self.assertEqual(m.mem[OUTPUT:OUTPUT+len(row)+2], row + b"\0\0")

        compare()
        rows = [b"", b"\x12\x34\0\0\x01\x03", b"\x00\x4e"*126, b"\x30\0"*127,
                b"\x99\x80"*128, b"\x04\xfc"*200, b"\x01\x10", b"\xff\xff", b"z\0"]
        for data in rows:
            log.append(data)
            m.mem[SOURCE:SOURCE+len(data)+2] = data + b"\0\0"
            m.run(0x4271b0, CLIENT, SOURCE)
            compare()
        for i in (0, 3, 5, 1, 2, 0, 1, 0):
            log.remove(i)
            m.run(0x427218, CLIENT, i)
            compare()
        with self.assertRaises(IndexError):
            log.remove(0)
        with self.assertRaises(ValueError):
            log.append(b"\xff")

    def test_effects(self):
        m = self.m
        slots = [None]*24
        for index_, key, handle in ((0, 10, 50), (5, 12, 60), (8, 13, -1), (23, 10, 90)):
            addr = 0x88000 + index_*0x100
            slots[index_] = state.Actor(key, handle)
            m.store(CLIENT+0x7500+index_*4, addr)
            m.store(addr+12, key)
            m.store(addr+36, handle)
        self.assertEqual(m.run(0x414ef0, CLIENT, 10), 0x88000 + 23*0x100)
        m.store(CLIENT+0x71f8, 10)
        plays, finds = [], []
        def find(r):
            self.assertEqual(r[4:7], [CLIENT+0x6618, 0x1234, 0x15])
            finds.append(True)
            m.store(r[7], 0x22200)
            r[2] = int(found)

        def play(r):
            self.assertEqual(r[4], CLIENT+0x9100)
            extra = tuple(signed(m.read(r[9]+4*i)) for i in range(8))
            plays.append(state.Playback(r[5], r[6] & 0xffffffff, r[7], r[8],
                                        extra[:extra.index(-1)+1]))

        m.hooks.update({0x8006a8: find, 0x897fa8: play})
        for src, dst, others, duration, found in itertools.product(
                (10, 12, 13, -1, 14), (10, 12, 13, -1, 14),
                ([], [10, 14, 12], [10]*7), (0, 300, 500), (False, True)):
            model = state.EffectWindow(10, 10, 1500, now=1200)
            for offset, value in ((0x2bb40, model.start), (0x2bb48, model.end),
                                  (0x7568, model.now)):
                m.store(CLIENT+offset, value, 8)
            for i, key in enumerate(others):
                m.store(SOURCE+i*4, key)
            expected = model.resolve(slots, src, dst, others, duration, 0x1234,
                                     {(0x1234, 0x15): 0x22200} if found else {})
            m.run(0x41edb8, CLIENT, src, dst, len(others), SOURCE, duration, 0x1234)
            self.assertEqual(plays, [expected] if expected else [])
            self.assertEqual(len(finds), int(src in (10, 12) and dst in (10, 12)))
            self.assertEqual(m.read(CLIENT+0x2bb40, 8), model.start)
            self.assertEqual(m.read(CLIENT+0x2bb48, 8), model.end)
            plays.clear()
            finds.clear()

    def test_mastery_controls(self):
        m = self.m
        m.store(SOURCE+0x18, CLIENT)
        sounds = []
        m.hooks[0x8c42f0] = lambda r: sounds.append(tuple(r[4:6]))
        for current, delta in itertools.product(range(101), (-101, -1, 0, 1, 101)):
            m.store(SOURCE+0x1a8, current)
            m.run(0x483778, SOURCE, delta)
            percent, sound = state.mastery_percent(current, delta)
            self.assertEqual(m.read(SOURCE+0x1a8), percent)
            self.assertEqual(sounds, [(CLIENT+4, sound)])
            sounds.clear()

    def test_mastery_change(self):
        m = self.m
        m.store(MASTERY, CLIENT)
        seen = []
        def read(r):
            self.assertEqual(r[4], SOURCE)
            addr, width, n = r[5:8]
            self.assertEqual(n, 1)
            m.store(addr, {1: 3, 4: new}[width], width)

        m.hooks = {
            0x503ba0: read,
            0x456ff0: lambda r: seen.append(("string", r[5])),
            0x8091c0: lambda r: seen.append(("format", r[5])),
            0x419890: lambda r: seen.append(("notice", r[6])),
        }
        for old, new in itertools.product((0, 1, 2, 10, 500), repeat=2):
            m.store(MASTERY+12, old)
            m.run(0x4428c0, MASTERY, SOURCE)
            self.assertEqual(m.read(MASTERY+12), new)
            self.assertEqual(m.read(MASTERY+16), new)
            notice = state.mastery_notice(old, new)
            self.assertEqual(seen, [] if notice is None else
                             [("string", notice), ("format", 0x200), ("notice", 7)])
            seen.clear()

    def test_mastery_records(self):
        """Exercise all nine branches on bounded, already dispatched records."""
        m, model = self.m, state.Mastery()
        base, pool = MASTERY+0xac, 0xa0000
        m.store(MASTERY, CLIENT)
        m.store(MASTERY+4, CLIENT+4)
        seen = []
        def clear(r):
            self.assertEqual(r[4:6], [MASTERY+0x400, 0])
            for i, value in enumerate((0, 8, pool, 0, -1, -1)):
                m.store(r[4]+4*i, value)
            for i in range(8):
                m.store(pool+160*i+0x98, i+1 if i != 7 else -1)
            r[2] = 0
        def resize(r):
            self.assertIn(r[4]-base, (0x33c, 0x344, 0x34c))
            self.assertTrue(0 <= r[5] < 8)
            m.store(r[4], r[5])
            m.store(r[4]+4, 0xb0000+(r[4]-base)*0x200 if r[5] else 0)
            r[2] = 0
        def detail(r):
            self.assertEqual(r[4:6], [CLIENT+4, base])
            seen.append(("detail",))
            r[2] = 0 if accepted else -1
        m.hooks.update({0x444d98: clear, 0x445088: resize, 0x4451b0: resize,
                        0x4452d8: resize, 0x4805c8: detail,
                        0x130b70: lambda r: m.store(r[4], 0, r[6]),
                        0x428bc0: lambda r: seen.append(("value", signed(m.f[12]))),
                        0x456ff0: lambda r: seen.append(("notice", r[5])),
                        0x8091c0: lambda r: None, 0x419890: lambda r: None})
        def word(*values):
            return struct.pack("<"+"i"*len(values), *values)
        def var(*values):
            data = bytearray()
            for x in values:
                n = (x << 1) ^ (x >> 31)
                while n >= 128:
                    data.append(128 | (n & 127))
                    n >>= 7
                data.append(n)
            return bytes(data)
        def wide(text):
            return word(len(text)) + text.encode("utf-16le")
        def prefix(key):
            return var(-4096) + bytes((0, 2)) + var(key, 513) + bytes((12,))
        def row(key):
            return prefix(key) + var(256) + wide('row')
        def compare_row(addr, row):
            for offset, v in row.items():
                if isinstance(v, list):
                    self.assertEqual(m.read(addr+offset), len(v))
                    data = m.read(addr+offset+4)
                    for i, item in enumerate(v):
                        if offset == 0x33c:
                            self.assertEqual((m.read(data+i*8, 1), signed(m.read(data+i*8+4))), item)
                        elif offset == 0x344:
                            start = data+i*130
                            self.assertEqual(m.mem[start:start+len(item[0])+2], item[0]+bytes(2))
                            self.assertEqual(m.read(start+128, 1), item[1])
                        else:
                            start = data+i*128
                            self.assertEqual(m.mem[start:start+len(item)+2], item+bytes(2))
                elif isinstance(v, bytes):
                    self.assertEqual(m.mem[addr+offset:addr+offset+len(v)+2], v+bytes(2))
                else:
                    width = 1 if offset in (4, 5, 16, 17) else 4
                    self.assertEqual(m.read(addr+offset, width), v & 0xffffffff, (kind, offset))
        stats = var(*range(-20, 16)) + word(3, 70, 0x122, 999, -4, 2, 153)
        info = (prefix(70) + bytes((6,)) + var(*range(-100, -91)) + wide('abc') +
                var(44) + wide('second') + wide('third') + var(2) +
                bytes((2,)) + var(-145) + bytes((4,)) + var(500) +
                var(2) + wide('one') + bytes((7,)) + wide('two') + bytes((8,)) +
                var(2) + wide('entry') + wide('tail'))
        cases = [(1, word(123, 456)), (2, word(-1)), (3, word(35, 52)), (4, word(90)),
                 (8, word(7, 3) + row(70) + row(2) + row(70)),
                 (5, word(9, 70, 44, 66, 0x3f000000)+stats),
                 (7, word(2, 511)), (7, word(999, 256)), (6, word(12, 70, 0x3f800000)+stats),
                 (9, word(50)+info), (9, word(51)+info), (8, word(22, 0)), (7, word(70, 4)),
                 (0, b""), (10, b"")]
        for kind, payload in cases:
            accepted = not (kind == 9 and payload.startswith(word(51)))
            record = bytes((kind,))+payload
            m.store(MASTERY+0x418, 37)
            model.words[0x418] = 37
            self.read_fixture(record)
            pos, events = model.apply(record, accepted)
            m.run(0x4428c0, MASTERY, SOURCE)
            self.assertEqual((m.read(SOURCE+16), m.read(SOURCE+20)), (pos, 0), kind)
            self.assertEqual(pos, len(record), kind)
            self.assertEqual(seen, events, kind)
            seen.clear()
            for off, value in model.words.items():
                self.assertEqual(signed(m.read(MASTERY+off)), value, (kind, off))
            self.assertEqual(m.read(MASTERY+0x400), len(model.rows))
            for i, row_data in enumerate(model.rows):
                compare_row(pool+160*i, row_data)
            if model.detail:
                compare_row(base, model.detail)
            if not accepted:
                self.assertEqual(signed(m.read(base)), -1)
                self.assertEqual(m.read(base+0x33c, 24), 0)


if __name__ == "__main__":
    unittest.main()
