"""Compare reconstructed EE decisions with linked instruction words. No card I/O."""
import ctypes as ct
import copy
import hashlib
import itertools
import json
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_systems import EE, MASK64, OBJ, signed, maps
from tools import platform_evidence as evidence

I, U, P = ct.c_int32, ct.c_uint32, ct.c_void_p
MODE, COMPARE, TIME, PACKET = 0x10000010, 0x10000020, 0x90ef00, 0x164a80
Chunk = ct.CFUNCTYPE(I, P, I, P, U, U)


class Timer(ct.Structure):
    _fields_ = [("counter", ct.c_uint64), ("mode", U), ("handler_id", I), ("active", U)]


def returning(value):
    def service(registers):
        registers[2] = value
    return service


class Machine(EE):
    """Bound every writable global, request byte, and modeled MMIO register."""
    def __init__(self, image):
        super().__init__(image)
        self.extra = {}
        self.spans = [(TIME, 20), (MODE, 4), (COMPARE, 4), (0x90f58c, 8), (0x14a730, 8),
                      (0x164a24, 4), (PACKET, 48)]

    def read(self, a, n=4):
        if a in self.extra:
            return sum(self.extra[a+i] << (8*i) for i in range(n))
        return super().read(a, n)

    def store(self, a, v, n=4):
        if any(start <= a and a+n <= start+size for start, size in self.spans):
            for i in range(n):
                self.extra[a+i] = v >> (8*i) & 255
        else:
            super().store(a, v, n)


class Platform(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = evidence.PlatformEvidence()
        cc = os.environ.get("CC") or shutil.which("clang") or shutil.which("cc")
        cc = cc or r"C:\msys64\mingw64\bin\clang.exe"
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        path = Path(cls.tmp.name) / ("platform.dll" if os.name == "nt" else "platform.so")
        cmd = [cc, "-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic", "-O2", "-shared"]
        cmd += ["-Wl,--export-all-symbols"] if os.name == "nt" else ["-fPIC"]
        subprocess.run(cmd + ["-Iinclude", "src/eqoa_platform.c", "-o", str(path)],
                       cwd=maps.ROOT, check=True)
        cls.lib = ct.CDLL(str(path))
        if os.name == "nt":
            import _ctypes
            cls.addClassCleanup(_ctypes.FreeLibrary, cls.lib._handle)
        for name, args, result in (
                ("timer_init", [P, I], None), ("timer_interrupt", [P], U), ("timer_close", [P], None),
                ("card_status", [I, I, I, I, I, P], I), ("card_prepared", [I, ct.c_uint8], I),
                ("card_read_result", [I, I, I], I), ("card_write_result", [I, I, I], I),
                ("card_read_request", [P, I, U, I], I), ("card_write_request", [P, I, U, I, P], I),
                ("iop_card_write", [P, Chunk, P], I),
                ("options_finish_read", [P, I, U, U], I)):
            fn = getattr(cls.lib, "eqoa_"+name)
            fn.argtypes, fn.restype = args, result

    def test_platform_report(self):
        report = evidence.report(self.e)
        self.assertEqual(report, json.loads((maps.OUT / "platform_card.json").read_bytes()))
        self.assertEqual(len(report["requests"]), 19)
        self.assertEqual([a["command"] for a in report["requests"] if a["iop_handler"] is None],
                         [0x35])
        a, b = report["service_builds"]
        self.assertEqual([r["command"] for r in a["routes"]], [r["command"] for r in b["routes"]])
        self.assertEqual(len(a["routes"]), 18)

    def test_timer(self):
        timer = Timer()
        cpu = Machine(self.e)
        events = []
        for addr, argc in [(0x13ccc0, 1), (0x13bec0, 3), (0x13cd28, 1), (0x13bee0, 2)]:
            def record(r, addr=addr, argc=argc):
                events.append((addr, *r[4:4+argc]))
                r[2] = 17
            cpu.hooks[addr] = record
        cpu.run(0x804700)
        self.lib.eqoa_timer_init(ct.byref(timer), 17)
        self.assertEqual(events, [(0x13ccc0, 9), (0x13bec0, 9, 0x8047c0, -1), (0x13cd28, 9)])
        self.assertEqual(cpu.read(TIME, 20), int.from_bytes(bytes(timer)[:20], "little"))
        self.assertEqual((cpu.read(MODE), cpu.read(COMPARE)), (timer.mode, 0x493e))
        for start in (0, 1, 0xfffffffe, 0xffffffff, 2**63-1, MASK64-1, MASK64):
            timer.counter = start
            cpu.store(TIME, start, 8)
            cpu.store(MODE, 0)
            self.assertEqual(cpu.run(0x8047c0), 0)
            self.assertEqual(self.lib.eqoa_timer_interrupt(ct.byref(timer)), cpu.read(MODE))
            cpu.run(0x8047f8)
            self.assertEqual(cpu.result64, timer.counter)
        self.assertEqual(cpu.system_events, [(0x8047e4, 15), (0x8047e8, 0x42000038)]*7)
        cpu.run(0x804780)
        self.lib.eqoa_timer_close(ct.byref(timer))
        self.assertEqual(events[3:], [(0x13ccc0, 9), (0x13bee0, 9, 17), (0x13cd28, 9)])
        self.assertEqual(cpu.read(TIME, 20), int.from_bytes(bytes(timer)[:20], "little"))

    def test_status(self):
        cpu = Machine(self.e)
        cpu.hooks[0x803550] = returning(0)
        cases = 0
        for typ, flag, value, result, sync, out in itertools.product(
                range(4), (0, 1), (-107, 8), (*range(-11, 2), 12), (-1, 1), (0, OBJ)):
            events = []
            def info(r):
                self.assertEqual(r[4:6], [0, 0])
                events.append("get")
                for addr, data in zip(r[6:9], (typ, value, flag)):
                    cpu.store(addr, data)
                r[2] = -1 if len(events) == 1 else 0
            def poll(r):
                self.assertEqual(r[4:6], [1, 0])
                events.append("poll")
                cpu.store(r[6], result)
                r[2] = 0 if len(events) == 3 else sync
            cpu.hooks.update({0x114130: info, 0x113ff8: poll, 0x116d38: lambda r: events.append("wait")})
            cpu.store(OBJ, 123)
            actual = cpu.run(0x8035c8, out)
            self.assertEqual(events, ["get", "get", "poll", "wait", "poll"])
            host = I(123)
            self.assertEqual(self.lib.eqoa_card_status(sync, typ, value, flag, result,
                                                       ct.byref(host) if out else None), actual)
            self.assertEqual(host.value, signed(cpu.read(OBJ)))
            cases += 1
        print(f"{cases} status comparisons, {cpu.steps} steps")

    def test_file_completion(self):
        cpu = Machine(self.e)
        self.assertEqual(self.e.literal(0x905e60), "/%s/%s")
        cpu.hooks.update({0x803550: returning(0), 0x8034e0: returning(0x800),
                          0x131470: returning(0)})
        cases = 0
        for writing, opened, result, closed in itertools.product(
                (False, True), (-5, -4, -3, -1, 0, 7), (-4, -3, -1, 0, 7, 8), (-3, 0)):
            events = []
            replies = iter([opened, result, closed])
            def fmt(r):
                self.assertEqual(r[5:8], [0x905e60, 0x800, OBJ])
            def sync(r):
                self.assertEqual(r[4], 0)
                cpu.store(r[6], next(replies))
                events.append("sync")
                r[2] = 1
            def op(r):
                self.assertEqual((r[4], r[5], r[7]), (0, 0, 0x202 if writing else 1))
                events.append("open")
            def transfer(r):
                self.assertEqual(r[4:7], [opened, 0x900, 8])
                events.append("write" if writing else "read")
                r[2] = 0
            cpu.hooks.update({0x132be0: fmt, 0x113978: op, 0x113ff8: sync,
                              0x113ad8: lambda r: events.append("close"),
                              0x114818: lambda r: events.append("flush"),
                              (0x113e10 if writing else 0x113cf8): transfer})
            expected = ["open", "sync"]
            if opened >= 0:
                expected += ["write", "flush", "sync"] if writing else ["read", "sync"]
                if result >= 0:
                    expected += ["close", "sync"]
            fn = self.lib.eqoa_card_write_result if writing else self.lib.eqoa_card_read_result
            actual = signed(cpu.run(0x804528 if writing else 0x804398, OBJ, 0x900, 8))
            self.assertEqual(fn(opened, result, closed), actual)
            self.assertEqual(events, expected)
            self.assertEqual(cpu.read(0x90f58c), int(writing))
            cases += 1
        print(f"{cases} completion comparisons, {cpu.steps} steps")

    def test_request_fields(self):
        cpu = Machine(self.e)
        cpu.store(0x164a24, 1)
        cpu.store(0x14a734, 9)
        rand = random.Random(0x113e10)
        for addr in (0x13c230, 0x13c460, 0x13e798):
            cpu.hooks[addr] = returning(0)
        cases = 0
        for write, align, length in itertools.product((False, True), range(16),
                                                       (0, 1, 7, 8, 15, 16, 17, 31, 32, 1024)):
            captured = []
            def rpc(r):
                captured.append(r[4:12])
                r[2] = 0
            cpu.hooks[0x13f088] = rpc
            initial = rand.randbytes(48)
            for i, val in enumerate(initial):
                cpu.store(PACKET+i, val, 1)
            request = (ct.c_uint8 * 48).from_buffer_copy(initial)
            source = OBJ+align
            cpu.mem[source:source+length] = rand.randbytes(length)
            self.assertEqual(cpu.run(0x113e10 if write else 0x113cf8, 5, source, length), 0)
            self.assertEqual(captured, [[0x164a00, 6 if write else 5, 1, PACKET,
                                         48, 0x165fc0, 4, 0 if write else 0x113c68]])
            if write:
                status = self.lib.eqoa_card_write_request(request, 5, source, length,
                                                          bytes(cpu.mem[source:source+length]))
            else:
                status = self.lib.eqoa_card_read_request(request, 5, source, length)
            self.assertEqual(status, 0)
            self.assertEqual(bytes(request), cpu.read(PACKET, 48).to_bytes(48, "little"))
            self.assertEqual(cpu.read(0x14a730), 6 if write else 5)
            cases += 1
        print(f"{cases} request comparisons, {cpu.steps} steps")

    def test_iop_write(self):
        # The selected IOP words use ordinary scalar operations shared with EE.
        # Every LW has an independent successor before its consumer.
        reports = json.loads((maps.OUT / "platform_card.json").read_bytes())
        cases = 0
        for build in reports["service_builds"]:
            raw = (evidence.DISC / build["directory"] / "MCSERV.IRX").read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), build["service"])
            (_, _, code), = evidence.segments(raw)
            image = copy.copy(self.e)
            cpu = EE(image)
            def fetch(pc):
                self.assertTrue(0x9dc <= pc < 0xae8)
                return evidence.word(code, pc)
            image.read = fetch
            for align, size in itertools.product((0, 1, 15), (0, 8, 16, 17, 8192, 8193, 16400)):
                for fail_at, short in itertools.product(range(5), (False, True)):
                    request = (ct.c_uint8 * 48)()
                    prefix = bytes(range(16))
                    self.assertEqual(self.lib.eqoa_card_write_request(
                        request, 7, 0x70000+align, size, prefix), 0)
                    cpu.mem[0x32d0:0x3300] = bytes(request)
                    actual, expected, pending = [], [], []
                    def reply(events, count):
                        return count if len(events) != fail_at else (count-1 if short else -4)
                    def transfer(r):
                        self.assertEqual(r[6], 0x12d0)
                        pending.append((r[5], r[7]))
                        r[2] = 0
                    def write(r):
                        fd, source, count = r[4:7]
                        if source == 0x32f0:
                            actual.append((fd, bytes(cpu.mem[source:source+count]), 0, count))
                        else:
                            self.assertEqual(source, 0x12d0)
                            addr, requested = pending.pop()
                            self.assertEqual(count, requested)
                            actual.append((fd, None, addr, count))
                        r[2] = reply(actual, count)
                    def host(_, fd, inline, addr, count):
                        expected.append((fd, ct.string_at(inline, count) if inline else None, addr, count))
                        return reply(expected, count)
                    cpu.hooks.update({0x10d8: transfer, 0x11ac: write})
                    result = signed(cpu.run(0x9dc, 0x32d0))
                    self.assertEqual(self.lib.eqoa_iop_card_write(request, Chunk(host), None), result)
                    self.assertEqual(expected, actual)
                    self.assertFalse(pending)
                    self.assertEqual(cpu.mem[0x32d0:0x3300], bytes(request))
                    cases += 1
            self.assertEqual(cpu.visited, set(range(0x9dc, 0xae8, 4)))
        print(f"{cases} IOP write comparisons, {len(cpu.visited)} distinct handler PCs per build")

    def test_prepared_marker(self):
        cpu = Machine(self.e)
        self.assertEqual(self.e.literal(0x905e78), "%s")
        cpu.hooks.update({0x8034e0: returning(0x800), 0x132be0: returning(0)})
        for result, last in itertools.product((-7, -2, -1, 0, 7, 8, 9), (0, 55, 56, 57, 255)):
            def read(r):
                self.assertEqual(r[6], 8)
                cpu.store(r[5]+7, last, 1)
                r[2] = result
            cpu.hooks[0x804398] = read
            self.assertEqual(self.lib.eqoa_card_prepared(result, last), signed(cpu.run(0x803be8)))

    def test_options(self):
        cpu = Machine(self.e)
        self.assertEqual(self.e.literal(0x909448), "game.opt")
        rand = random.Random(0x8bedc0)
        def clear(r):
            self.assertEqual(r[4:7], [OBJ, 0, 1024])
            cpu.mem[OBJ:OBJ+1024] = bytes(1024)
            r[2] = OBJ
        cpu.hooks[0x130b70] = clear
        cases = 0
        for count, feature, disc, value, error in itertools.product(
                (-2, -1, 0, 1023, 1024), (0, 256), range(5), (0, 1, 2, 3, 4, 255), range(3)):
            raw = bytearray(rand.randbytes(1024))
            struct.pack_into("<I", raw, 0, int(error == 1))
            struct.pack_into("<I", raw, 1020, 0 if error == 2 else 0x1234567)
            raw[0x96] = value
            def read(r):
                self.assertEqual(r[4:7], [0x909448, OBJ, 1024])
                if count > 0:
                    cpu.mem[OBJ:OBJ+count] = raw[:count]
                r[2] = count
            cpu.hooks.update({0x804398: read, 0x8bcd68: returning(disc), 0x8be578: returning(feature)})
            result = signed(cpu.run(0x8bedc0, OBJ))
            image = (ct.c_uint8 * 1024).from_buffer_copy(raw)
            self.assertEqual(self.lib.eqoa_options_finish_read(image, count, feature, disc), result)
            self.assertEqual(bytes(image), cpu.mem[OBJ:OBJ+1024])
            cases += 1
        print(f"{cases} options comparisons, {cpu.steps} steps")


if __name__ == "__main__":
    unittest.main()
