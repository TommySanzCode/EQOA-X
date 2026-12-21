"""Differential tests against real instruction words, on synthetic data only.

This small scalar interpreter follows selected client and platform routines
on synthetic memory, with optional service callbacks for differential tests.
"""
from __future__ import annotations

import ctypes as ct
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
from tools import character_stream as cs, map_systems as maps


def signed(value, bits=32):
    sign = 1 << (bits - 1)
    return ((value & (sign*2-1)) ^ sign) - sign


STREAM, OBJ, BUFFER, STACK = 0x100, 0x400, 0x10000, 0x30000
MASK32, MASK64 = (1 << 32)-1, (1 << 64)-1


class EE:
    """Execute the scalar subset on valid fixtures. No console services."""
    def __init__(self, evidence):
        self.e = evidence
        self.mem = bytearray(STACK)
        self.arrays = {}  # field address -> (count, allocated address)
        self.hooks = {}  # optional pc -> fixture callback(registers)
        self.system_events = []  # observed SYNC/EI, no hardware effects
        self.init = {evidence.callees(f)[1] for f in evidence.callees(0x4f4658)[1:] + [0x4f5398]}
        self.visited = set()
        self.steps = 0

    def read(self, a, n=4):
        if maps.CLIENT <= a < maps.CLIENT + len(self.e.images[maps.CLIENT]):
            off = a - maps.CLIENT
            data = self.e.images[maps.CLIENT][off:off+n]
        else:
            if a < STREAM or a+n > STACK:
                raise AssertionError(f"bad fixture read {a:#x}")
            data = self.mem[a:a+n]
        return int.from_bytes(data, "little")

    def store(self, a, v, n=4):
        if a < STREAM or a+n > STACK or a % n:
            raise AssertionError(f"bad fixture store {a:#x}")
        self.mem[a:a+n] = (v & ((1 << (n*8))-1)).to_bytes(n, "little")

    def run(self, start, *args):
        r = [0]*32
        f = [0]*32  # raw MTC1/SWC1 transfers, no arithmetic
        r[4:4+len(args)] = args
        r[29] = STACK
        pc, following = start, start+4
        for _ in range(400_000):
            if pc == 0:
                if r[29] != STACK or any(r[16:24]):
                    raise AssertionError("unrestored frame")
                self.result64 = r[2] & MASK64
                return r[2] & MASK32
            if pc in self.hooks:
                self.hooks[pc](r)
                pc, following = r[31], r[31]+4
                continue
            # Default stubs for typed array initializers, memcpy and strlen/strlen16.
            if pc in self.init:
                count, addr = self.arrays[r[4]]
                if count != r[5]:
                    raise AssertionError("array count mismatch")
                self.store(r[4], count)
                self.store(r[4]+4, addr)
                r[2] = 0
                pc, following = r[31], r[31]+4
                continue
            if pc == 0x1309bc:
                dst, src, size = r[4:7]
                if min(src, dst) < STREAM or size < 0 or max(src, dst)+size > STACK:
                    raise AssertionError("invalid copy")
                self.mem[dst:dst+size] = self.mem[src:src+size]
                r[2] = dst
                pc, following = r[31], r[31]+4
                continue
            if pc in (0x1338a8, 0x809378):
                width = 1 if pc == 0x1338a8 else 2
                r[2] = next(n for n in range(256) if not self.read(r[4] + n*width, width))
                pc, following = r[31], r[31]+4
                continue

            self.visited.add(pc)
            self.steps += 1
            here, w = pc, self.e.read(pc)
            pc, following = following, following+4
            op, fn = w >> 26, w & 63
            s, t, d, shift = w >> 21 & 31, w >> 16 & 31, w >> 11 & 31, w >> 6 & 31
            x, y = r[s], r[t]
            imm = signed(w, 16)
            address = (x + imm) & MASK32
            if w in (0x0000000f, 0x42000038):
                self.system_events.append((here, w))
            elif op == 0:
                if fn == 0: r[d] = signed(y << shift)
                elif fn == 2: r[d] = (y & MASK32) >> shift
                elif fn == 3: r[d] = signed(y) >> shift
                elif fn == 4: r[d] = signed(y << (x & 31))
                elif fn == 8: following = x
                elif fn == 9: r[d], following = here+8, x  # jalr
                elif fn == 10:
                    if not y: r[d] = x
                elif fn == 11:
                    if y: r[d] = x
                elif fn == 24: r[d] = signed(signed(x) * signed(y))
                elif fn == 33: r[d] = signed(x + y)
                elif fn == 35: r[d] = signed(x - y)
                elif fn == 36: r[d] = x & y
                elif fn == 37: r[d] = x | y
                elif fn == 39: r[d] = ~(x | y)
                elif fn == 42: r[d] = int(x < y)
                elif fn == 43: r[d] = int((x & MASK64) < (y & MASK64))
                elif fn == 45: r[d] = signed(x+y, 64)
                else: raise AssertionError(f"unhandled special word {w:#x} at {here:#x}")
            elif op == 2:
                following = (w & 0x3ffffff) << 2
            elif op == 3:
                r[31] = here + 8
                following = (w & 0x3ffffff) << 2
            elif op in (4, 5, 6, 20, 21) or (op == 1 and t in (0, 1, 2, 3)):
                taken = {1: x < 0 if t in (0, 2) else x >= 0, 4: x == y, 5: x != y,
                         6: x <= 0, 20: x == y, 21: x != y}[op]
                if taken: following = here + 4 + imm*4
                elif op in (20, 21) or (op == 1 and t in (2, 3)):
                    pc, following = following, following+4
            elif op == 9: r[t] = signed(x + imm)
            elif op == 10: r[t] = int(x < imm)
            elif op == 11: r[t] = int((x & MASK64) < (imm & MASK64))
            elif op == 12: r[t] = x & (w & 65535)
            elif op == 13: r[t] = x | (w & 65535)
            elif op == 14: r[t] = x ^ (w & 65535)
            elif op == 15: r[t] = signed(imm << 16)
            elif op == 17 and s == 4: f[d] = y & MASK32
            elif op == 25: r[t] = signed(x + imm, 64)
            elif op in (26, 27, 44, 45):  # little-endian LDL/LDR/SDL/SDR
                left = op in (26, 44)
                start = address & ~7 if left else address
                size = (address & 7) + 1 if left else 8 - (address & 7)
                shift = (8 - size) * 8 if left else 0
                if op in (44, 45):
                    for i in range(size):
                        self.store(start + i, y >> (shift + 8*i), 1)
                else:
                    mask = ((1 << (8*size))-1) << shift
                    r[t] = signed((y & ~mask) | (self.read(start, size) << shift), 64)
            elif op == 30: r[t] = signed(self.read(address, 16), 64)
            elif op == 31: self.store(address, y & MASK64, 16)
            elif op == 32: r[t] = signed(self.read(address, 1), 8)
            elif op == 35: r[t] = signed(self.read(address))
            elif op == 36: r[t] = self.read(address, 1)
            elif op == 37: r[t] = self.read(address, 2)
            elif op == 40: self.store(address, y, 1)
            elif op == 41: self.store(address, y, 2)
            elif op == 43: self.store(address, y)
            elif op == 55: r[t] = signed(self.read(address, 8), 64)
            elif op == 57: self.store(address, f[t])
            elif op == 63: self.store(address, y, 8)
            else: raise AssertionError(f"unhandled word {w:#x} at {here:#x}")
            r[0] = 0
        raise AssertionError("instruction budget exceeded")


def fixture(e, count):
    cpu = EE(e)
    rand = random.Random(20744 + count)
    raw = cpu.mem
    next_array = 0x800

    def scalar():
        return rand.randrange(-(1 << 31), 1 << 31)

    def fill_array(a, layout):
        nonlocal next_array
        address = next_array if count else 0
        next_array += count * layout.stride
        cpu.arrays[a] = (count, address)
        struct.pack_into("<II", raw, a, count, address)
        rows = []
        for i in range(count):
            pos = address + i*layout.stride
            fields = {}
            for off in layout.signed:
                value = scalar()
                cpu.store(pos+off, value)
                fields[hex(off)] = value
            if layout.extra == "nested":
                fields["0x8"] = fill_array(pos+8, cs.CHAT_ITEM)
            if layout.extra == "wide_strings":
                for off, text in ((16, "Hello \u2606"*i), (272, "M\u00e9nu"+str(i))):
                    chars = text.encode("utf-16le")
                    raw[pos+off:pos+off+len(chars)] = chars
                    fields[hex(off)] = chars.hex()
            if layout.extra == "word":
                raw[pos+32:pos+36] = rand.randbytes(4)
                fields["0x20"] = raw[pos+32:pos+36].hex()
            if layout.extra == "byte":
                off = layout.signed[-1]+4
                fields[hex(off)] = raw[pos+off] = rand.randrange(256)
            rows.append(fields)
        return rows

    header = {}
    edges = [-2147483648, 2147483647, 0, -1, 1, 63, -64, 64, -65, 8191, 8192, -8193]
    for i, off in enumerate((0, 4, *cs.HEADER_INTS)):
        v = edges[i] if i < len(edges) else scalar()
        cpu.store(OBJ+off, v)
        header[hex(off)] = v
    name = b"X"*23 if count else b""
    raw[OBJ+8:OBJ+8+len(name)] = name
    header["0x8"] = name.hex()
    for off in (128, 140):
        raw[OBJ+off:OBJ+off+12] = rand.randbytes(12)
        header[hex(off)] = raw[OBJ+off:OBJ+off+12].hex()
    arrays = {a.label: fill_array(OBJ + a.offset, a) for a in cs.ARRAYS}
    struct.pack_into("<8I", raw, STREAM, BUFFER, BUFFER, 65536, 0, 0, 0, 0, 0)
    return cpu, {"header": header, "arrays_by_inferred_name": arrays}


class Systems(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = maps.Evidence()

    def test_stream(self):
        # Writer and reader run original instruction words in both directions.
        for n in (0, 1, 3):
            cpu, expected = fixture(self.e, n)
            initial = bytes(cpu.mem[OBJ:BUFFER])
            self.assertEqual(cpu.run(0x4f4558, STREAM, OBJ), STREAM)
            end = cpu.read(STREAM+12)
            self.assertEqual(cpu.read(STREAM+20), 0)
            data = bytes(cpu.mem[BUFFER:BUFFER+end])
            self.assertEqual(cs.decode(data), expected)
            cpu.mem[OBJ:BUFFER] = bytes(BUFFER-OBJ)
            self.assertEqual(cpu.run(0x4f4658, STREAM, OBJ), STREAM)
            self.assertEqual(cpu.read(STREAM+16), end)
            self.assertEqual(cpu.read(STREAM+20), 0)
            self.assertEqual(bytes(cpu.mem[OBJ:BUFFER]), initial)
            print(f"rows per array {n}, {end} bytes, {cpu.steps} steps, {len(cpu.visited)} distinct PCs")

    def test_strict_offline_reader(self):
        cpu, _ = fixture(self.e, 1)
        cpu.run(0x4f4558, STREAM, OBJ)
        data = bytes(cpu.mem[BUFFER:BUFFER+cpu.read(STREAM+12)])
        for invalid in (b"", data[:-1], data+b"x", b"\x80\0", b"\xff"*5,
                        b"\0\0\x18\0\0\0", bytes(58)+b"\x01"):
            with self.assertRaises(ValueError):
                cs.decode(invalid)

    def test_dispatch(self):
        cpu = EE(self.e)
        actions, dispatch, effects = maps.spell_actions(self.e)
        self.assertEqual((len(actions), len(dispatch), effects), (12, 17, 238))
        self.assertEqual(sum(r["count"] for r in dispatch), 5151)
        for item in actions:
            self.assertEqual(cpu.run(0x509728, item["action"]), int(item["resource_id"], 16))
            self.assertEqual(cpu.run(0x509810, item["action"]), item["interval"])
            self.assertEqual(item["event_lists"][0][0], 15)
        for code in (-1, 12, 13, 2147483647):
            self.assertEqual(cpu.run(0x509728, code), 0)
            self.assertEqual(cpu.run(0x509810, code), 3000)

    def test_metadata(self):
        cpu = EE(self.e)
        tables = maps.virtual_tables(self.e)
        self.assertEqual(len(tables), 79)
        self.assertEqual(sum(len(t["slots"]) for t in tables), 576)
        groups = maps.character_schema(self.e)["key_groups_by_inferred_name"]
        self.assertEqual(len(groups), 18)
        for group in groups.values():
            for i, key in enumerate(group["keys"]):
                ptr = cpu.run(int(group["accessor"], 16), i)
                self.assertEqual(self.e.strings[ptr], key)

    def test_inventory(self):
        # These fixtures never invoke heap services and need no intercepted calls.
        cc = os.environ.get("CC") or shutil.which("clang") or shutil.which("cc")
        cc = cc or r"C:\msys64\mingw64\bin\clang.exe"
        with tempfile.TemporaryDirectory() as tmp:
            library = Path(tmp) / ("inventory.dll" if os.name == "nt" else "inventory.so")
            cmd = [cc, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-pedantic", "-shared"]
            cmd += ["-Wl,--export-all-symbols"] if os.name == "nt" else ["-fPIC"]
            cmd += ["-Iinclude", "src/eqoa_inventory.c", "-o", str(library)]
            subprocess.run(cmd, cwd=maps.ROOT, check=True)
            lib = ct.CDLL(str(library))
            try:
                self.compare_items(lib.eqoa_subtract_item)
            finally:
                if os.name == "nt":
                    import _ctypes
                    _ctypes.FreeLibrary(lib._handle)

    def compare_items(self, subtract):
        subtract.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_size_t, ct.c_int32, ct.c_int32]
        subtract.restype = ct.c_int
        rand = random.Random(0x408ab0)
        cpu = EE(self.e)
        cases = 0
        for count in range(1, 7):
            original = bytearray(rand.randbytes(8 + 0x2fc*count))
            struct.pack_into("<i", original, 0, count)
            for i in range(count):
                struct.pack_into("<II", original, 8 + 0x2fc*i + 0x2dc, 0, 0)
                struct.pack_into("<i", original, 0x2ec + 0x2fc*i, 12+i)
            end = OBJ + len(original)
            for slot in range(count):
                for amount in (0, 5, 12+slot):
                    live = (ct.c_uint8 * len(original)).from_buffer_copy(original)
                    cpu.mem[OBJ:end] = original
                    cpu.run(0x408ab0, OBJ, slot, amount)
                    self.assertEqual(subtract(live, ct.byref(live, 8), count, slot, amount), 0)
                    self.assertEqual(bytes(live), cpu.mem[OBJ:end])
                    cases += 1
        print(f"{cases} inventory comparisons, {cpu.steps} steps, {len(cpu.visited)} distinct PCs")
        # Guard behavior belongs to this implementation only.
        original[8+0x2dc] = 1
        live = (ct.c_uint8 * len(original)).from_buffer_copy(original)
        for capacity, slot, amount, status in [(6, -1, 1, 1), (6, 6, 1, 1), (5, 0, 1, 1),
                                              (6, 0, -1, 1), (6, 0, 13, 1), (6, 0, 12, 2)]:
            self.assertEqual(subtract(live, ct.byref(live, 8), capacity, slot, amount), status)
            self.assertEqual(bytes(live), original)


def write_sample():
    cpu, expected = fixture(maps.Evidence(), 1)
    cpu.run(0x4f4558, STREAM, OBJ)
    data = bytes(cpu.mem[BUFFER:BUFFER+cpu.read(STREAM+12)])
    if cpu.read(STREAM+20) or cs.decode(data) != expected:
        raise AssertionError("sample did not match")
    path = maps.OUT / "systems_sample.bin"
    if not path.exists():
        with path.open("xb") as out:
            out.write(data)
    elif path.read_bytes() != data:
        raise FileExistsError("refusing to replace a different sample")
    print(f"Verified synthetic sample of {len(data)} bytes at {path}")


if __name__ == "__main__":
    if sys.argv[1:] == ["--sample"]:
        write_sample()
    else:
        unittest.main()
