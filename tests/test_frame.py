"""Differentially test selected frame, focus, journal and draw instructions."""
import ctypes as c
import itertools
import json
import math
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import frame_ee as ee, frame_index, map_systems as maps
from tools.frame_window import WindowTree, Selection, GAME_CHILDREN

U, I, B, P = c.c_uint32, c.c_int32, c.c_uint8, c.c_void_p
CLIENT, CLOCK, SAMPLE = 0x10000, 0x80000, 0x81000
FOCUS, ACTIVE, LOADING = CLIENT+0x2bd40, CLIENT+0x2bd44, CLIENT+0x2bb8c
PADS, KEYS = CLIENT+0x7190, CLIENT+0x7090
TABLES = (0x531c40, 0x532b90, 0x539fa8, 0x535c78)
STORED = (0x348, 0x180, 0xb744)
KEY = c.CFUNCTYPE(None, P, P, B, c.c_int)
MSG = c.CFUNCTYPE(None, P, P, P, P)
DRAW = c.CFUNCTYPE(None, P, P)
PAYLOAD = c.CFUNCTYPE(None, P, P, c.c_uint16)
END = c.CFUNCTYPE(None, P)
GAME_CALL = c.CFUNCTYPE(None, P, U, I)
MOVE_CALL = c.CFUNCTYPE(None, P, U, c.c_float, c.c_float)


class Axes(c.Structure):
    _fields_ = [(name, c.c_float) for name in ('forward', 'lateral', 'turn', 'pitch', 'orbit')]


class Motion(c.Structure):
    _fields_ = [('invert', U), ('walk', U), ('blocked', U), ('last_arrival', U),
                ('set_heading', U), ('underwater', U), ('surface', U), ('heading', c.c_float)]


class Location(c.Structure):
    _fields_ = [('handle', I), ('x', c.c_float), ('y', c.c_float), ('z', c.c_float)]


class Steering(c.Structure):
    _fields_ = [('locations', Location*24), ('handle', I), ('follow', I), ('follow_id', I),
                ('field', I), ('previous', I), ('liquid', U), ('target_time', c.c_uint64),
                ('start', c.c_int64), ('end', c.c_int64), ('manual', c.c_float*3),
                ('terp', c.c_float), ('heading', c.c_float), ('pitch', c.c_float),
                ('view', c.c_float), ('motion', Motion), ('axes', Axes)]


class Actor(c.Structure):
    _fields_ = [('table', U), ('identity', I), ('flags18', U), ('flags25a', U), ('field256', U)]


class Game(c.Structure):
    _fields_ = [('menu', P), ('mode', I), ('panel', I), ('enabled', I), ('held', I),
                ('cycle', I), ('visible69c', U), ('visible6c4', U), ('color', U),
                ('reply', U), ('cycle_time', c.c_uint64), ('camera', I), ('option', I),
                ('client74', I), ('flags', I), ('local', I), ('target', I), ('alternate', I),
                ('group', I), ('count', I), ('ids', I*5), ('field', U), ('latch', U),
                ('toggle', U), ('control', U*2), ('deadline', c.c_int64),
                ('actors', Actor*24), ('on_call', GAME_CALL)]


class Pad(c.Structure):
    _fields_ = [('header', U), ('lane', U*20)]


class Child(c.Structure):
    _fields_ = [('parent', U), ('left', U), ('right', U), ('child', P)]


class Window(c.Structure):
    _fields_ = [('table', U), ('visible', I), ('stored', I), ('field30', I),
                ('root', U), ('nodes', c.POINTER(Child))]


class Frame(c.Structure):
    _fields_ = [('active', P), ('loading', P), ('focus', P), ('ui_focus', P),
                ('reset', U*3), ('loading_callback', U), ('blocked', I), ('edit_mode', I),
                ('now', c.c_int64), ('enabled_at', c.c_int64), ('keys', B*256),
                ('pad', Pad), ('journal', c.c_uint64), ('scene', c.c_uint64), ('transport', P),
                ('stop', U), ('connection', U), ('key_method', KEY), ('msg', MSG),
                ('draw', DRAW), ('payload', PAYLOAD), ('end', END), ('context', P), ('game', P)]


def window(i):
    return 0x100000 + i*0x10000


class FrameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = maps.Evidence()
        cls.cpu = ee.FrameEE(cls.e)
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cc = os.environ.get("CC") or shutil.which("clang") or shutil.which("cc")
        cc = cc or r"C:\msys64\mingw64\bin\clang.exe"
        path = Path(tmp.name) / ("frame.dll" if os.name == "nt" else "frame.so")
        cmd = [cc, "-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic",
               "-ffp-contract=off", "-O2", "-shared"]
        cmd += ["-Wl,--export-all-symbols"] if os.name == "nt" else ["-fPIC"]
        subprocess.run(cmd + ["-Iinclude", "src/eqoa_frame.c", "src/eqoa_keys.c", "-lm", "-o", str(path)],
                       cwd=maps.ROOT, check=True)
        cls.lib = c.CDLL(str(path))
        if os.name == "nt":
            import _ctypes
            cls.addClassCleanup(_ctypes.FreeLibrary, cls.lib._handle)
        for name, args, result in (("key", [P, B, B], None), ("pad", [P, P], None),
                                   ("pad_decode", [P, P], None),
                                   ("axes", [P, I, P], I),
                                   ("motion", [P, Axes, P, MOVE_CALL], None),
                                   ("move", [P, P, MOVE_CALL], I),
                                   ("focus", [P, P], None), ("draw", [P], None),
                                   ("journal", [P, P, c.c_size_t], c.c_size_t),
                                   ("entity_test", [U, B], c.c_int)):
            method = getattr(cls.lib, "eqoa_frame_" + name)
            method.argtypes, method.restype = args, result

    @classmethod
    def tearDownClass(cls):
        print(f"Frame comparisons reached {len(cls.cpu.visited)} instruction addresses, "
              f"{cls.cpu.steps} steps")

    def setUp(self):
        self.f = Frame()
        self.ws = [Window(TABLES[i % 4], 1) for i in range(10)]
        self.host = [c.addressof(w) for w in self.ws]
        self.addr = dict(zip(self.host, map(window, range(len(self.ws)))))
        self.addr[None] = 0
        self.calls, self.actual = [], []
        self.forward = False
        self.m = m = self.cpu
        m.mem[CLIENT:0x340000] = bytes(0x340000-CLIENT)
        m.hooks = {}
        m.watch = {}
        self.f.key_method = KEY(self.key_hook)
        self.f.msg = MSG(self.msg_hook)
        self.f.draw = DRAW(self.draw_hook)
        self.f.payload = PAYLOAD(lambda _, p, n: self.actual.append(
            ("data", c.string_at(p, n), self.f.journal, self.f.scene)))
        self.f.end = END(lambda _: self.actual.append(("end", self.f.scene)))
        for i, w in enumerate(self.ws):
            m.store(window(i)+0x20, w.table)
            m.store(window(i)+0x1c, w.visible)
            for slot in (0x1c, 0x24, 0x2c, 0x34):
                target = self.e.pointer(w.table + slot)
                if slot == 0x24 and w.table in TABLES[:3]:
                    continue
                m.hooks[target] = lambda r, s=slot: self.virtual(r, s)
        self.configure(1, 0, 0, 0)

    def configure(self, index, now, enabled, block, mode=0):
        f, m = self.f, self.m
        f.focus = self.host[index] if index is not None else None
        f.now, f.enabled_at, f.blocked, f.edit_mode = now, enabled, block, mode
        m.store(FOCUS, self.addr[f.focus])
        m.store(ee.TIMER, now, 8)
        m.store(CLIENT+0x50320, enabled, 8)
        m.store(CLIENT+0xc1b0, block)
        m.store(ee.EDIT_MODE, mode)

    def virtual(self, r, slot):
        m, w = self.m, r[4]
        if slot == 0x34:
            self.calls.append((w, *r[5:9], m.read(CLIENT+0xc168, 12)))
            if self.forward:
                m.store(FOCUS, window(2))
        elif slot == 0x1c:
            self.calls.append(("draw", w))
            if self.forward:
                m.store(ACTIVE, window(3))
        else:
            self.calls.append(("key", w, r[5], slot == 0x2c, m.read(KEYS+r[5], 1),
                               m.read(CLIENT+0x7568, 8)))
            if self.forward:
                m.store(FOCUS, window(2))

    def key_hook(self, _, w, key, down):
        f = self.f
        self.actual.append(("key", self.addr[w], key, down, f.keys[key], f.journal))
        if self.forward:
            f.focus = self.host[2]

    def msg_hook(self, _, w, old, new):
        self.actual.append((self.addr[w], self.addr[old], 0x127, self.addr[old],
                            self.addr[new], int.from_bytes(bytes(self.f.reset), "little")))
        if self.forward:
            self.f.focus = self.host[2]

    def draw_hook(self, _, w):
        self.actual.append(("draw", self.addr[w]))
        if self.forward:
            self.f.active = self.host[3]

    def compare(self):
        f, m = self.f, self.m
        self.assertEqual(self.calls, self.actual)
        self.calls.clear()
        self.actual.clear()
        self.assertEqual(self.addr[f.focus], m.read(FOCUS))
        self.assertEqual(bytes(f.keys), m.mem[KEYS:KEYS+256])
        self.assertEqual(bytes(f.pad), m.mem[PADS:PADS+84])
        for i, off in enumerate(STORED):
            self.assertEqual(self.ws[i].stored & 0xffffffff, m.read(window(i)+off))
        self.assertEqual(self.ws[1].field30, m.read(window(1)+0x30))
        self.assertEqual(f.stop, m.read(CLIENT+0x5c))
        self.assertEqual(f.journal, m.read(CLIENT+0x7568, 8))
        self.assertEqual(f.scene, m.read(CLIENT+0x7590+0x480, 8))

    def test_key(self):
        for i, key, state, gate in itertools.product(
                (0, 1, 2, 3, None), (0, 0x13, 0x8a, 0x8e, 255), (0, 1, 2, 255),
                ((0, 0, 0), (0, 1, 0), (-3, -4, 0), (1 << 42, 15, -1), (0, 1 << 40, 0))):
            self.configure(i, *gate)
            if i is not None and i < 3:
                self.ws[i].stored = 0x8a
                self.m.store(window(i) + STORED[i], 0x8a)
            self.ws[1].field30 = 7
            self.m.store(window(1)+0x30, 7)
            self.m.run(0x41b040, CLIENT, key, state)
            self.lib.eqoa_frame_key(c.byref(self.f), key, state)
            self.compare()

    def test_index(self):
        self.assertEqual(frame_index.frame_index(self.e),
                         json.loads((maps.OUT / "frame.json").read_text(encoding="utf8")))


    def test_game(self):
        f, m = self.f, self.m
        game = Game()
        f.game, game.menu = c.addressof(game), self.host[3]
        game.on_call = GAME_CALL(lambda _, target, detail: self.actual.append((target, detail)))
        wnd, menu, edit = window(4), window(3), window(6)
        opt, actor = 0x90000, 0x91000
        self.ws[4].table = 0x533f98
        for field, value in ((0x20, self.ws[4].table), (0x18, CLIENT), (0x684, menu),
                             (0x688, window(5)), (0x690, edit), (0x69c, window(7)),
                             (0x6c4, window(8))):
            m.store(wnd+field, value)
        m.store(CLIENT+0x2bb78, wnd)
        m.store(CLIENT+0x71f8, 22)
        m.store(CLIENT+0x2be50, 77)
        game.local, game.alternate = 22, 77
        for n, identity in enumerate((11, 22, 33, 44, 55)):
            m.store(CLIENT+0x2bd7c+n*0x34, identity)
            game.ids[n] = identity
        m.store(CLIENT+0x7568, 0x100000004, 8)
        f.journal = 0x100000004
        m.store(CLIENT+0x7590+0x480, 0x100000004, 8)
        f.scene = f.journal
        m.store(actor+0x54, 0x53ec80)
        m.store(actor+12, 44)
        m.hooks[self.e.pointer(0x533f98+0x34)] = lambda r: self.virtual(r, 0x34)
        m.hooks[0x8bed80] = lambda r: r.__setitem__(2, opt)
        m.hooks[0x809378] = lambda r: r.__setitem__(2, int(bool(m.read(CLIENT+0x4f0b8, 2))))
        notices = []
        m.hooks[0x456ff0] = lambda r: notices.append(r[5])
        m.hooks[0x4a2240] = lambda r: self.calls.append((0x4a2240, notices[-1]))
        m.hooks[0x809180] = lambda r: self.calls.append((0x809180, r[6])) if r[5] == 32 else None
        for target in (0x419c58, 0x491550, 0x4915a8, 0x49b8a0, 0x420fc0,
                       0x4bf6d0, 0x47e120, 0x4a1248):
            m.hooks[target] = lambda r, t=target: self.calls.append((t, 0))
        for target in (0x414218, 0x48fc88, 0x4a31e0, 0x4915f0, 0x4a10a0, 0x4241c0,
                       0x416698, 0x414188, 0x431a28, 0x8c7da8, 0x8c7d70):
            m.hooks[target] = lambda r, t=target: self.calls.append((t, r[5]))
        m.hooks[0x430640] = lambda r: self.calls.append((0x430640, r[7]))

        def run(key, down, mode, enabled, seed, flags=0, kind=0):
            self.configure(4, 0, 0, 0)
            game.enabled, game.mode, game.panel = enabled, mode, seed % 3
            game.visible69c, game.visible6c4 = 1, seed & 1
            game.reply, game.cycle, game.color, game.held = seed & 1, -1, 0, 0
            game.cycle_time = 1
            game.camera, game.option, game.client74 = seed % 4, seed % 3, seed & 1
            game.flags = seed & 2
            game.group, game.count = seed % 3, 1 + seed % 5
            game.field, game.target, game.latch = 17, 44, seed & 1
            game.toggle, game.deadline = (seed >> 1) & 1, (0, f.journal+1, f.journal)[seed % 3]
            game.control[0] = game.control[1] = 0
            self.ws[3].visible = int(seed % 3 == 2)
            game.actors[23] = Actor(0x53ec80 if seed % 7 else 0, 44, seed & 8 and 2, flags, kind)
            m.store(CLIENT+0x7500+23*4, actor if game.actors[23].table else 0)
            m.store(actor+0x18, game.actors[23].flags18, 1)
            m.store(actor+0x25a, flags, 2)
            m.store(actor+0x256, kind, 1)
            m.store(CLIENT+0x71e4, game.latch, 1)
            m.store(CLIENT+0x71e8, game.deadline, 8)
            m.store(CLIENT+0x4f0b8, game.reply, 2)
            m.store(wnd+0x40, game.cycle_time, 8)
            m.store(opt+6, game.option, 1)
            m.store(opt+0x95, game.toggle, 1)
            fields = ((wnd+0x50, 'mode'), (wnd+0x54, 'panel'), (wnd+0x5c, 'enabled'),
                      (wnd+0x678, 'held'), (wnd+0x3c, 'cycle'), (window(7)+28, 'visible69c'),
                      (window(8)+28, 'visible6c4'), (edit+0x24, 'color'), (CLIENT+0x704c, 'camera'),
                      (CLIENT+0x74, 'client74'), (CLIENT+0x50304, 'flags'),
                      (CLIENT+0x2bd74, 'group'), (CLIENT+0x2be4c, 'count'),
                      (CLIENT+0x2bb64, 'field'), (CLIENT+0xc140, 'target'))
            for addr, name in fields:
                m.store(addr, getattr(game, name))
            m.store(CLIENT+0x6dc0, 0, 8)
            m.store(menu+28, self.ws[3].visible)
            m.run(0x41b040, CLIENT, key, down)
            self.lib.eqoa_frame_key(c.byref(f), key, down)
            where = (hex(key), down, mode, enabled, seed, flags, kind)
            self.assertEqual(self.calls, self.actual, where)
            self.compare()
            for addr, name in fields:
                self.assertEqual(m.read(addr), getattr(game, name) & 0xffffffff, (name, where))
            self.assertEqual(m.read(menu+28), self.ws[3].visible, where)
            self.assertEqual(m.read(wnd+0x40, 8), game.cycle_time, where)
            self.assertEqual(m.read(CLIENT+0x71e4, 1), game.latch, where)
            self.assertEqual(m.read(CLIENT+0x71e8, 8), game.deadline, where)
            self.assertEqual([m.read(CLIENT+0x6dc0+i*4) for i in range(2)], list(game.control), where)

        for key, down, mode in itertools.product(range(256), (0, 1), (0, 2, 0x1e, 0x21, 0x26)):
            run(key, down, mode, 1, key+mode+down)
        for key in range(256):
            run(key, 1, 0, 0, key+1)
        for key, seed in itertools.product((49, 50, 51, 52, 53, 54, 0x88, 0x89, 0x91, 0x92,
                                            0x8d, 0x86, 0x90, 0x72), range(16)):
            run(key, 1, 0, 1, seed)
        for key, flag, kind in itertools.product((0x85, 0x86), (0, 1, 2, 8, 11, 0x80), range(6)):
            run(key, 1, 0, 1, 5, flag, kind)


    def test_axes(self):
        m, f, g = self.m, self.f, Game()
        f.game = c.addressof(g)
        opt = 0x90000
        m.hooks[0x8bed80] = lambda r: r.__setitem__(2, opt)
        m.store(CLIENT+0x2bb78, window(4))
        rng = random.Random(0x40f168)
        for camera, mode, invert in itertools.product(range(4), range(42), (0, 1)):
            g.camera, g.mode = camera, mode
            axes = Axes()
            m.store(CLIENT+0x704c, camera)
            m.store(window(4)+0x50, mode)
            m.store(opt+7, invert, 1)
            for i in range(0x11, 0x19):
                f.keys[i] = rng.choice((0, 1, 2, 255))
                m.store(KEYS+i, f.keys[i], 1)
            raw = bytes(rng.randrange(256) for _ in range(6))
            self.lib.eqoa_frame_pad_decode(c.byref(f.pad), raw)
            m.mem[PADS:PADS+84] = bytes(f.pad)
            ok = self.lib.eqoa_frame_axes(c.byref(f), invert, c.byref(axes))
            self.assertEqual(ok, 1)
            m.run(0x40f168, CLIENT, stop=0x40f64c, final_sp=ee.STACK-0x150)
            expected = struct.pack("<5I", *(m.f[i] for i in (22, 25, 27, 24, 23)))
            self.assertEqual(bytes(axes), expected, (camera, mode, invert))

    def test_full_driver(self):
        """Run 0040f168 to its actual return. Only library math, options,
        messages and the final movement/camera methods use substitutes."""
        m, f, g = self.m, self.f, Game()
        f.game = c.addressof(g)
        opt, connection = 0x90000, 0x92000
        clock = (U*5)(300, 0, 0, 0, 0)
        f.transport, f.connection = c.addressof(clock), 1
        m.store(CLIENT+0x7560, CLOCK)
        m.store(CLIENT+0x7564, connection)
        m.store(CLOCK+0x1a8, clock[0])
        m.store(CLIENT+0x2bb78, window(4))
        m.hooks = {0x8bed80: lambda r: r.__setitem__(2, opt)}
        bits = lambda x: struct.unpack("<I", struct.pack("<f", x))[0]
        real = lambda i: struct.unpack("<f", struct.pack("<I", m.f[i]))[0]
        for target, fn in ((0x126470, math.sin), (0x126368, math.cos)):
            m.hooks[target] = lambda r, op=fn: m.f.__setitem__(0, bits(op(real(12))))
        for target, fn in ((0x1270c0, math.atan2), (0x1271e8, math.fmod)):
            m.hooks[target] = lambda r, op=fn: m.f.__setitem__(0, bits(op(real(12), real(13))))
        m.hooks[0x456ff0] = lambda r: r.__setitem__(2, r[5])
        m.hooks[0x809180] = lambda r: m.store(r[4], r[8])
        m.hooks[0x4a2240] = lambda r: self.calls.append((0x4a2240, m.read(r[5]), 0))
        m.hooks[0x4a2260] = lambda r: self.calls.append((0x4a2260, r[5], 0))
        g.on_call = GAME_CALL(lambda _, t, x: self.actual.append((t, x, 0)))
        emit = MOVE_CALL(lambda _, t, x, y: self.actual.append((t, bits(x), bits(y))))

        def method(r, target):
            self.assertEqual(r[4], CLIENT+0x6dd0)
            x = 0 if target == 0x89e6d0 else m.f[12]
            y = m.f[13] if target in (0x8a1788, 0x8a19b8, 0x8a16f8, 0x8a1280) else 0
            self.calls.append((target, x, y))

        for pc, target in self.e.calls(0x40f168):
            if 0x40ff88 < pc <= 0x410130 and target not in (0x8a2028, 0x8a2050):
                m.hooks[target] = lambda r, t=target: method(r, t)
        snapshots = []
        def capture(r):
            snapshots.append((struct.pack("<5I", *(m.f[i] for i in (22, 25, 27, 24, 23))),
                              r[16], m.read(r[29]+0x44), real(29)))
        m.watch[0x40ff4c] = capture
        # Keep this function's coverage independent of the earlier axis test.
        all_pcs, m.visited = m.visited, set()
        rng = random.Random(0x40f64c)
        cases = itertools.product(range(4), range(2), range(180))
        for camera, invert, n in itertools.chain(cases, [(-1, 0, 1), (4, 1, 7)]):
            s = Steering()
            g.camera, g.mode = camera, (0x26, 0, 2)[n % 3]
            s.motion.invert = invert
            s.motion.blocked = int(n % 29 == 0)
            s.motion.last_arrival = clock[0] - 8000 if n % 31 == 0 else clock[0]
            s.manual[:] = (rng.choice((0.0, 6.28, 1.0)), rng.choice((-1.56, 1.56, 0.3)), 0.25)
            s.terp = 0.99 if n % 7 == 0 else 1
            s.heading = rng.choice((0, 0.1, -0.12, 0.3, 3, 6.25))
            s.pitch = rng.choice((0, -0.2, 0.1))
            s.view = rng.choice((0, -3.13, 3, 3.13, 2.6))
            g.local = 101 if n == 1 else 45
            g.target = rng.choice((47, 47, -1, 45, 123))
            s.handle, s.follow, s.follow_id = -123, int(n % 5 != 0), 46
            g.group, g.count, g.ids[:] = int(n % 13 != 0), 5, (45, 1, 2, 3, 46)
            if n % 17 == 0: g.ids[4] = 4
            if n % 19 == 0: s.follow_id = 45
            g.latch, g.client74 = int(n % 7 == 0), int(n % 4 == 0)
            g.control[:] = (int(n % 11 != 0), int(n % 23 != 0))
            s.previous, s.field = int(n % 4 == 0), int(n % 8 == 0)
            s.liquid = rng.choice((0, 4, 8, 0x800, 0x1000, 0x1ffc))
            f.journal = 0x100001000
            s.target_time = f.journal - rng.choice((-1, 0, 999, 1000, 1001))
            s.start, s.end = f.journal - rng.choice((-1, 0, 1)), f.journal + rng.choice((0, 1))
            axes = (rng.choice((-1, 0, 0, 1)), rng.choice((-1, 0.25, 1)), -0.1,
                    rng.choice((-0.71, -0.7, 0, 0, 0.7, 0.71)))
            for i, v in enumerate(axes):
                f.pad.lane[i] = bits(v)
            m.mem[PADS:PADS+84] = bytes(f.pad)
            m.store(window(4)+0x50, g.mode)
            m.store(opt+7, invert, 1)
            m.store(connection+0xa8, s.motion.last_arrival)
            m.store(CLIENT+0x71e4, g.latch, 1)
            for offset, value in ((0x7568, f.journal), (0x71f0, s.target_time),
                                  (0x2bb40, s.start), (0x2bb48, s.end)):
                m.store(CLIENT+offset, value, 8)
            for offset, value in ((0x74, g.client74), (0x78, s.follow), (0x7c, s.follow_id),
                                  (0x63c4, s.field), (0x50318, s.previous), (0x6e34, s.handle),
                                  (0x704c, camera), (0x71f8, g.local), (0xc140, g.target),
                                  (0x2bd74, g.group), (0x2be4c, g.count), (0x6ec8, s.liquid),
                                  (0x6dc0, g.control[0]), (0x6dc4, g.control[1]),
                                  (0x6dc8, s.motion.blocked), (0x6f14, bits(s.heading)),
                                  (0x6f18, bits(s.pitch)), (0x6fd4, bits(s.view)),
                                  (0x7088, bits(s.terp))):
                m.store(CLIENT+offset, value)
            m.mem[CLIENT+0x707c:CLIENT+0x7088] = bytes(s.manual)
            for i, key in enumerate(g.ids):
                m.store(CLIENT+0x2bd7c+i*0x34, key)
            for i, identity in ((0, 45), (2, 46), (3, 47), (23, 46)):
                entity = 0xb0000+i*0x100
                g.actors[i] = Actor(0x53ec80, identity)
                handle = 0xc0000+i*0x100
                if (i == 23 and n % 9 == 0) or (i == 0 and n % 37 == 0):
                    handle = -1
                m.store(CLIENT+0x7500+i*4, entity)
                m.store(entity+12, identity)
                m.store(entity+0x24, handle)
                m.store(entity+0x30, CLIENT+0x7590)
                x, y, z = rng.choice((-1, 0, 0, 0.3, 1)), rng.choice((-2, -1, 0, 1, 2)), rng.choice(
                    (-4, 0, 2.99, 3, 4, 6, 6.01, 10))
                if not i: x = y = z = 0
                s.locations[i] = Location(handle, x, y, z)
                if handle != -1:
                    m.mem[handle+0x44:handle+0x50] = bytes(s.locations[i])[4:]
            case = camera, invert, n
            m.run(0x40f168, CLIENT)
            self.assertEqual(self.lib.eqoa_frame_move(c.byref(f), c.byref(s), emit), 1)
            raw, walk, set_heading, heading = snapshots.pop()
            self.assertEqual(raw, bytes(s.axes), case)
            self.assertEqual((walk, set_heading), (s.motion.walk, s.motion.set_heading), case)
            if set_heading:
                self.assertAlmostEqual(heading, s.motion.heading, delta=3e-7, msg=case)
            self.assertEqual(m.mem[CLIENT+0x707c:CLIENT+0x7088], bytes(s.manual), case)
            for offset, value in ((0x74, g.client74), (0x78, s.follow),
                                  (0x50318, s.previous), (0x6e34, s.handle)):
                self.assertEqual(m.read(CLIENT+offset), value & 0xffffffff, (case, offset))
            self.assertEqual(m.read(CLIENT+0x71e4, 1), g.latch, case)
            self.assertEqual(len(self.calls), len(self.actual), case)
            for expected, actual in zip(self.calls, self.actual):
                if expected[0] == 0x8a1c80:
                    self.assertEqual(expected[0], actual[0], case)
                    self.assertLessEqual(abs(expected[1]-actual[1]), 1, case)
                else:
                    self.assertEqual(expected, actual, case)
            self.calls.clear()
            self.actual.clear()

        missing = set(range(0x40f168, 0x410194, 4)) - m.visited
        print("Driver instructions outside fixtures:", ", ".join(f"{x:08x}" for x in sorted(missing)))
        m.visited.update(all_pcs)

    def test_motion(self):
        m, f, g = self.m, self.f, Game()
        f.game = c.addressof(g)
        opt, connection = 0x90000, 0x92000
        clock = (U*5)(17, 0, 0, 0, 0)
        m.store(CLOCK+0x1a8, clock[0])
        bits = lambda x: struct.unpack("<I", struct.pack("<f", x))[0]
        emit = MOVE_CALL(lambda _, routine, x, y: self.actual.append((routine, bits(x), bits(y))))
        axes = Axes(0.25, -0.75, 0.5, 1.25, -1.0)
        fp = dict(zip((22, 25, 27, 24, 23), struct.unpack("<5I", bytes(axes))))
        fp[29] = bits(0.125)
        def method(r, target):
            self.assertEqual(r[4], CLIENT+0x6dd0)
            if target in (0x8a2028, 0x8a2050):
                r[2] = s.underwater if target == 0x8a2028 else s.surface
                return
            if target in (0x8a1788, 0x8a19b8):
                self.assertEqual(r[5], CLIENT+0x198)
            if target == 0x89e6d0:
                self.assertEqual(r[5:8], [CLIENT+400, CLIENT+0x7590, 1])
            x = 0 if target == 0x89e6d0 else m.f[12]
            y = m.f[13] if target in (0x8a1788, 0x8a19b8, 0x8a16f8, 0x8a1280) else 0
            self.calls.append((target, x, y))

        for pc, target in self.e.calls(0x40f168):
            if 0x40ff88 < pc <= 0x410130:
                m.hooks[target] = lambda r, t=target: method(r, t)
        for camera, invert, walk, gate, liquid, age in itertools.product(
                range(4), range(2), range(2), range(4), range(3), (0, 1, 2, 7999, 8000, 0xffffffff)):
            g.camera = camera
            g.control[0], g.control[1] = int(gate != 1), int(gate != 2)
            f.transport = c.addressof(clock) if age != 1 else None
            f.connection = int(age != 2)
            s = Motion(invert, walk, gate == 3, clock[0]-age, walk, liquid == 1, liquid == 2, 0.125)
            m.store(CLIENT+0x704c, camera)
            m.store(CLIENT+0x6dc4, g.control[1])
            m.store(CLIENT+0x6dc8, s.blocked)
            m.store(CLIENT+0x7560, CLOCK if f.transport else 0)
            m.store(CLIENT+0x7564, connection if f.connection else 0)
            m.store(connection+0xa8, s.last_arrival)
            m.store(opt+7, invert, 1)
            m.store(ee.STACK+0x44, s.set_heading)
            regs = {2: g.control[0], 16: walk, 17: CLIENT, 18: CLIENT+0x6dd0,
                    21: CLIENT+0x7590, 22: CLIENT+400, 23: opt}
            m.run(0x40ff4c, registers=regs, floats=fp, stop=0x410138)
            self.lib.eqoa_frame_motion(c.byref(f), axes, c.byref(s), emit)
            self.assertEqual(self.calls, self.actual, (camera, invert, walk, gate, liquid, age))
            self.calls.clear()
            self.actual.clear()

    def test_decode(self):
        m = self.m
        src = SAMPLE+0x100
        for n in range(256):
            raw = bytes((n, 255-n, n, (n+1) % 256, (n+37) % 256, 255-n))
            m.mem[src+0x3e:src+0x44] = raw
            m.store(SAMPLE, 0xcafebabe)
            pad = Pad(0xcafebabe)
            m.run(0x8be0c8, registers={16: src, 17: SAMPLE}, stop=0x8be374)
            self.lib.eqoa_frame_pad_decode(c.byref(pad), raw)
            self.assertEqual(bytes(pad), m.mem[SAMPLE:SAMPLE+84])
            self.assertEqual(m.read(src+0x34), 1)

    def test_pad(self):
        rng = random.Random(0x41b108)
        for n in range(150):
            self.forward = n % 3 == 0
            self.configure(n % 4 if n % 13 else None, n, n + (n % 7 == 0), n % 19 == 0, n % 2)
            data = Pad(rng.getrandbits(32))
            for i in range(20):
                data.lane[i] = rng.choice((0, 0x80000000, 0xbf800000, 0x3f800000, 0x3e400000))
            addr = SAMPLE + 4*(n % 2)
            self.m.mem[addr:addr+84] = bytes(data)
            self.m.run(0x41b108, CLIENT, addr)
            self.lib.eqoa_frame_pad(c.byref(self.f), c.byref(data))
            self.compare()

    def test_focus(self):
        f, m = self.f, self.m
        for old, new, loading, self.forward in itertools.product(
                (None, 0, 1, 2, 3), (None, 0, 1, 2, 3), (None, 1), (False, True)):
            self.configure(old, 0, 0, 0)
            f.active = self.host[0]
            f.loading = self.host[loading] if loading is not None else None
            nxt = self.host[new] if new is not None else None
            m.store(ACTIVE, window(0))
            m.store(LOADING, self.addr[f.loading])
            for i in range(3):
                f.reset[i] = i+1
                m.store(CLIENT+0xc168+4*i, i+1)
            m.run(0x422c98, CLIENT, self.addr[nxt])
            self.lib.eqoa_frame_focus(c.byref(f), nxt)
            self.compare()
            self.assertEqual(m.read(ee.UI_FOCUS), self.addr[f.ui_focus])
            self.assertEqual(m.read(ACTIVE), self.addr[f.active])
            self.assertEqual(m.read(CLIENT+0xc168, 12), int.from_bytes(bytes(f.reset), "little"))
            for offset in (0x6b0, 0x25c):
                self.assertEqual(m.read(CLIENT+0x6638+offset), 0x40a758 if f.loading_callback else 0)
                self.assertEqual(m.read(CLIENT+0x6638+offset+4), CLIENT if f.loading_callback else 0)

    def child_fixture(self):
        m, tree = self.m, WindowTree()
        blocks = {}
        def alloc(r):
            slot = max(blocks, default=0x1ff000) + 0x1000
            self.assertLess(r[4], 0x1000)
            self.assertNotIn(slot, blocks)
            blocks[slot] = r[4]
            r[2] = slot
        m.hooks = {0x8e0ad8: alloc, 0x8e0a60: lambda r: blocks.pop(r[4])}
        return m, tree, blocks

    def test_game_child_teardown(self):
        m, tree, blocks = self.child_fixture()
        game, table = window(0), TABLES[0]
        fields = {}
        def destroy(r):
            self.assertEqual(m.read(r[4]+0x14), 0)
            self.calls.append(("destroy", r[4], r[5]))
        m.hooks[self.e.pointer(table+12)] = destroy
        m.hooks[0x4cbe28] = lambda r: self.calls.append(("cleanup", r[4]))
        m.run(0x8c7b18, game)
        order = list(GAME_CHILDREN) + [0x714, 0x750, 0x754]
        random.Random(0x49acc8).shuffle(order)
        for i, offset in enumerate(order):
            child = 0x160000+i*0x800
            m.run(0x8c7b18, child)
            m.store(child+0x20, table)
            m.store(game+offset, child)
            fields[offset] = child
            for _ in range(2):
                m.run(0x8c7c38, game, child)
                tree.add(game, child)
                self.assertEqual(m.read(child+0x14), game)
                self.assertEqual(m.read(game), len(tree.children(game))+1)
        self.assertEqual(list(blocks.values()), [64*20])
        self.assertEqual(m.run(0x49acc8, game), 0)
        self.assertEqual(self.calls, tree.release_game(game, fields))
        for offset, value in fields.items():
            self.assertEqual(m.read(game+offset), value)
        self.calls.clear()
        m.run(0x8c7b60, game, 2)
        self.assertEqual(self.calls, tree.release_base(game))
        self.assertFalse(blocks)

    def test_menu_selection(self):
        m, tree, blocks = self.child_fixture()
        parent, owner, child = window(0), window(1), window(2)
        row = window(3)
        m.run(0x8c7b18, owner)
        m.store(owner+0x14, parent)
        m.store(owner+0x18, CLIENT)
        m.store(owner+0x24, row)
        m.store(row+8, row+0x100)
        tree.add(parent, owner)
        model = Selection(owner)
        for a in (0x4566c8, 0x8c4630, 0x8c4b78, 0x4566f0, 0x8c4678, 0x8c4bd8):
            m.hooks[a] = lambda r: None
        def allocate(r):
            self.calls.append(("allocate", r[4]))
            r[2] = child
        def release(r):
            self.assertEqual(m.read(r[4]+0x14), 0)
            self.calls.append(("destroy", r[4], 3))
        m.hooks[0x515d68] = allocate
        m.hooks[0x8e08c0] = release
        m.hooks[0x4b9890] = lambda r: self.calls.append(("refresh", r[4], m.read(r[4]+0x24)))
        m.hooks[self.e.pointer(TABLES[0]+0x34)] = lambda r: self.calls.append(
            ("message", *r[4:9]))
        for nested, action in ((0, 0), (2, 0), (3, 0), (0, 0), (4, 9), (0, 8), (5, 0), (0, 6)):
            m.store(row+0x114, nested)
            m.store(row+0x118, action)
            m.store(row+0x11c, 17)
            m.run(0x4b8ed0, owner)
            self.assertEqual(self.calls, model.select(tree, nested, action, 17, child))
            self.assertEqual(m.read(owner+0x28), model.child)
            if model.child:
                self.assertEqual(m.read(child+0x18), CLIENT)
                self.assertEqual(m.read(child+0x14), owner)
            self.calls.clear()
        m.run(0x8c7b60, owner, 2)
        self.assertFalse(blocks)

    def test_draw(self):
        m, f = self.m, self.f
        # A seven-node set plus two grandchildren. Node indices are arbitrary.
        for w, root, children in ((0, 4, [(4, 2, 3), (1, 0, 0), (1, 0, 0),
                                          (0, 1, 5), (4, 6, 7), (5, 0, 0), (5, 0, 0)]),
                                 (5, 1, [(0, 2, 0), (1, 0, 0)])):
            tree = (Child*(len(children)+1))()
            nodes = window(w)+0x100
            for i, (parent, left, right) in enumerate(children, 1):
                id_ = i if w == 0 else i+7
                tree[i] = Child(parent, left, right, self.host[id_])
                struct.pack_into("<4I", m.mem, nodes+i*0x14+4, parent, left, right, window(id_))
            m.store(window(w)+8, nodes)
            m.store(window(w)+12, root)
            self.ws[w].nodes, self.ws[w].root = tree, root
        for mask, self.forward in itertools.product(range(0, 1024, 13), (False, True)):
            for i in range(10):
                self.ws[i].visible = mask & (1 << i)
                m.store(window(i)+0x1c, self.ws[i].visible)
            f.active, f.loading = self.host[0], self.host[0 if mask % 7 == 0 else 9]
            m.store(ACTIVE, self.addr[f.active])
            m.store(LOADING, self.addr[f.loading])
            m.run(0x4135f8, registers={22: CLIENT}, stop=0x413628)
            self.lib.eqoa_frame_draw(c.byref(f))
            self.compare()
            self.assertEqual(m.read(ACTIVE), self.addr[f.active])

    def test_other_slots(self):
        m = self.m
        m.store(CLIENT, 0x526b40)
        m.store(CLIENT+0x7564, 0x12345678)
        result = m.run(0x41350c, registers={22: CLIENT}, stop=0x41352c)
        self.assertEqual(result, ee.STACK+0xc0)
        self.assertEqual(m.read(result, 8), (0xfb << 32) + 0x12345678)
        for table in (0x53ec80, 0x53f458):
            m.store(window(0)+0x54, table)
            for arg in range(256):
                result = m.run(0x41368c, registers={16: window(0), 5: arg}, stop=0x4136a0)
                self.assertEqual(result, self.lib.eqoa_frame_entity_test(table, arg))
        self.assertEqual(-1, self.lib.eqoa_frame_entity_test(0, 0x82))

    def test_journal(self):
        m, f = self.m, self.f
        def capture(r):
            self.assertEqual(r[4:6], [CLIENT, mask])

        def feed(r):
            nonlocal pos
            self.assertEqual(r[4], CLIENT+0x90)
            n = r[6]*r[7]
            self.assertLessEqual(pos+n, len(data))
            m.mem[r[5]:r[5]+n] = data[pos:pos+n]
            pos += n

        def payload(r):
            self.assertEqual(r[4], CLIENT)
            self.calls.append(("data", bytes(m.mem[r[5]:r[5]+r[6]]),
                               m.read(CLIENT+0x7568, 8), m.read(CLIENT+0x7590+0x480, 8)))

        m.hooks.update({0x413ce0: capture, 0x503508: feed, 0x414158: payload})
        for pc in (0x8d0720, 0x8d0730, 0x8d0750):
            m.hooks[pc] = lambda r: None
        m.hooks[0x4a2308] = lambda r: self.calls.append(("end", m.read(CLIENT+0x7568, 8)))
        for mask, connected, have_clock, delta in itertools.product(
                (1, 3), (0, 1), (0, 1), (0, 1000, 1001, 0xffffffff, 0x80000000)):
            pos = 0
            base = 0xffffff00
            clock = (U*5)(0, 11, 22, 33, base)
            f.transport = c.addressof(clock) if have_clock else None
            m.store(CLIENT+0x7560, CLOCK if have_clock else 0)
            for off, value in zip((0x1a8, 0x1b0, 0x1b4, 0x1b8, 0x1bc), clock):
                m.store(CLOCK+off, value)
            f.connection = connected
            m.store(CLIENT+0x7564, connected)
            f.stop = 0
            m.store(CLIENT+0x5c, 0)
            m.mem[ee.STACK-0x12000:ee.STACK] = bytes(0x12000)
            records = [(2, b"\x05\0abCDe"), (2, b"\x03\0xyz"), (3, b"\x8a\x02"),
                       (4, bytes(8)), (6, b""), (5, b"\x04\x03" + struct.pack("<20f", *range(20))),
                       (5, bytes(82)), (3, b"\x8e\0"), (0xff, b"")]
            data = b"".join(struct.pack("<BQ", t, base+delta+(1 << 35)-8+i)+payload
                            for i, (t, payload) in enumerate(records)) + b"trailing"
            m.run(0x41fcb0, CLIENT, mask)
            size = self.lib.eqoa_frame_journal(c.byref(f), data, len(data))
            self.assertEqual(pos, len(data)-8)
            self.assertEqual(size, pos)
            self.compare()
            self.assertEqual(list(clock), [m.read(CLOCK+off) for off in
                                           (0x1a8, 0x1b0, 0x1b4, 0x1b8, 0x1bc)])
        for data in (b"", b"\xfe"+bytes(8), b"\x02"+bytes(9), b"\x05"+bytes(89),
                     b"\x02"+bytes(8)+b"\xff\xff", b"\x03"+bytes(9)):
            self.assertEqual(0, self.lib.eqoa_frame_journal(c.byref(f), data, len(data)))


if __name__ == "__main__":
    unittest.main()
