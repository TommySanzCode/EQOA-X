"""Restricted scalar oracle for tests/test_frame.py. No BIOS or host services."""
import math
import struct

from .client_r5900 import signed, MASK32, MASK64

STACK = 0x380000
TIMER, UI_FOCUS, EDIT_MODE = 0x90ef00, 0x8ffaf4, 0x522c10
# The three release handlers and one hidden-result method have supplemental
# bodies outside functions.tsv. Include the movement epilogue delay slot.
SUPPLEMENTS = {0x488bd0: 64, 0x491cc0: 80, 0x4d3cc0: 80, 0x421568: 20,
               0x4135f8: 48, 0x41350c: 32, 0x41368c: 20, 0x8be0c8: 0x240,
               0x40f168: 0x410194-0x40f168}
ROUTINES = [
    0x41b040, 0x41b100, 0x41b108, 0x8047f8, 0x422c98, 0x412718,
    0x8c7e18, 0x86c808, 0x84dd28, 0x8c7cc0, 0x8c7ec0, 0x8c7f18,
    0x8c7f20, 0x41fcb0, 0x420208, 0x420210, 0x8d29e0, 0x87e130,
    0x510800, 0x50eed0, 0x8be4e8,
    0x49f478, 0x49f8d0, 0x421068, 0x4211b0, 0x4211e8, 0x4212f0,
    0x4214b8, 0x4215b8, 0x422d88, 0x414db0, 0x423150, 0x4230e8,
    0x4a2360, 0x4a2388, 0x4a2390, 0x4a2328, 0x4a3320, 0x4a33c0,
    0x8c7cb8, 0x414ef0, 0x456af0,
    0x4a20b8, 0x428b08, 0x8d2a10, 0x8d0800,
    0x83a038, 0x83a040, 0x83a060, 0x816e70, 0x816bd8, 0x882808,
    0x422ed0, 0x8a2028, 0x8a2050, 0x50fe78,
    0x8c7b18, 0x8c7b60, 0x8c7c38, 0x8c7c70, 0x8c7ea0, 0x8c7fd8,
    0x8c8030, 0x8c8098, 0x8c8140, 0x8c8290, 0x8c8388, 0x8c8440,
    0x8c84f8, 0x8c87a0, 0x8c8808, 0x8c8bc0, 0x8c8c00,
    0x49acc8, 0x4b8ed0, 0x4b8958, 0x4b89f8, 0x4b8a68, 0x4b8aa8, 0x8c7cb0,
]


class FrameEE:
    """Execute linked PCs only. The fixture supplies callbacks by target PC."""

    def __init__(self, evidence):
        ranges = {a: evidence.body(a) for a in ROUTINES}
        ranges.update({a: range(a, a+n, 4) for a, n in SUPPLEMENTS.items()})
        self.words = {p: evidence.read(p) for pcs in ranges.values() for p in pcs}
        self.mem = bytearray(0xa00000)
        self.code = []
        for base, image in evidence.images.items():
            self.mem[base:base+len(image)] = image
            self.code.append(range(base, base + len(image)))
        self.hooks = {}
        self.watch = {}
        self.visited = set()
        self.steps = 0

    def read(self, addr, n=4):
        if not (0x1000 <= addr <= STACK + 256 - n or
                any(addr in region and addr+n-1 in region for region in self.code)):
            raise AssertionError(f"unmapped read {addr:#x}")
        return int.from_bytes(self.mem[addr:addr+n], "little")

    def store(self, addr, value, n=4):
        if not (0x1000 <= addr <= STACK + 256 - n or
                (addr, n) in ((TIMER, 8), (UI_FOCUS, 4), (EDIT_MODE, 4))):
            raise AssertionError(f"unmapped store {addr:#x}")
        self.mem[addr:addr+n] = (value & ((1 << (n*8))-1)).to_bytes(n, "little")

    def run(self, start, *args, registers=None, stop=0, floats=None, final_sp=STACK):
        r, f, equal = [0]*32, [0]*32, False
        self.f = f
        for reg, value in (floats or {}).items():
            f[reg] = value
        r[4:4+len(args)] = args
        r[29] = STACK
        for reg, value in (registers or {}).items():
            r[reg] = value
        pc, following = start, start+4
        for _ in range(100000):
            if pc == stop:
                if r[29] != final_sp or (stop == 0 and any(r[16:24] + [r[30]])):
                    raise AssertionError("unrestored stack or saved registers")
                return r[2] & MASK32
            if pc in self.hooks:
                self.hooks[pc](r)
                pc, following = r[31], r[31]+4
                continue
            if pc in self.watch:
                self.watch[pc](r)
            self.visited.add(pc)
            self.steps += 1
            here, w = pc, self.words[pc]
            # Advance to delay slot. Branch-likely can annul that slot.
            pc, following = following, following+4
            op, fn = w >> 26, w & 63
            s, t, d, sh = w >> 21 & 31, w >> 16 & 31, w >> 11 & 31, w >> 6 & 31
            x, y = r[s], r[t]
            imm = signed(w, 16)
            a = (x + imm) & MASK32
            if op == 0:
                if fn == 0: r[d] = signed(y << sh)
                elif fn == 2: r[d] = signed((y & MASK32) >> sh)
                elif fn == 3: r[d] = signed(y) >> sh
                elif fn == 4: r[d] = signed(y << (x & 31))
                elif fn == 8: following = x
                elif fn == 9: r[d], following = here+8, x
                elif fn == 10:
                    if not y: r[d] = x
                elif fn == 11:
                    if y: r[d] = x
                elif fn == 24: r[d] = signed(signed(x) * signed(y))
                elif fn == 33: r[d] = signed(x + y)
                elif fn == 35: r[d] = signed(x - y)
                elif fn == 36: r[d] = x & y
                elif fn == 37: r[d] = x | y
                elif fn == 38: r[d] = x ^ y
                elif fn == 39: r[d] = ~(x | y)
                elif fn == 42: r[d] = int(x < y)
                elif fn == 43: r[d] = int((x & MASK64) < (y & MASK64))
                elif fn == 45: r[d] = signed(x+y, 64)
                elif fn == 47: r[d] = signed(x-y, 64)
                elif fn == 56: r[d] = signed(y << sh, 64)
                elif fn == 58: r[d] = (y & MASK64) >> sh
                elif fn == 60: r[d] = signed(y << (sh+32), 64)
                elif fn == 62: r[d] = (y & MASK64) >> (sh+32)
                elif fn == 63: r[d] = y >> (sh+32)
                else: raise AssertionError(f"unsupported special {w:#x} at {here:#x}")
            elif op == 1 and t in (0, 1, 2, 3):
                if (x >= 0) == bool(t & 1): following = here + 4 + imm*4
                elif t >= 2: pc, following = following, following+4
            elif op in (2,3):
                if op == 3: r[31] = here + 8
                following = ((here + 4) & 0xf0000000) | ((w & 0x3ffffff) << 2)
            elif op in (4, 5, 20, 21):
                if (x == y) == (op in (4, 20)): following = here + 4 + imm*4
                elif op in (20, 21): pc, following = following, following+4
            elif op in (6, 7, 22, 23):
                if (x > 0) == bool(op & 1): following = here + 4 + imm*4
                elif op >= 22: pc, following = following, following+4
            elif op == 9: r[t] = signed(x + imm)
            elif op == 25: r[t] = signed(x + imm, 64)  # DADDIU, exception reference count
            elif op == 10: r[t] = int(x < imm)
            elif op == 11: r[t] = int((x & MASK64) < (imm & MASK64))
            elif op == 12: r[t] = x & (w & 65535)
            elif op == 13: r[t] = x | (w & 65535)
            elif op == 14: r[t] = x ^ (w & 65535)
            elif op == 15: r[t] = signed(imm << 16)
            elif op == 17 and s == 4: f[d] = y & MASK32
            elif op == 17 and s == 20 and fn == 32:
                f[sh], = struct.unpack("<I", struct.pack("<f", signed(f[d])))
            elif op == 17 and s == 16 and fn in (0, 1, 2):
                # Host single-precision rounding for axes and stick scaling.
                left, right = struct.unpack("<ff", struct.pack("<II", f[d], f[t]))
                value = (left+right, left-right, left*right)[fn]
                f[sh], = struct.unpack("<I", struct.pack("<f", value))
            elif op == 17 and s == 16 and fn == 3:
                # DIV.S in CLIENT position correction. The fixture uses finite
                # values with nonzero divisor. EE exception bits are unmodeled.
                left, right = struct.unpack("<ff", struct.pack("<II", f[d], f[t]))
                f[sh], = struct.unpack("<I", struct.pack("<f", left / right))
            elif op == 17 and s == 16 and fn == 4:
                operand, = struct.unpack("<f", struct.pack("<I", f[t]))
                f[sh], = struct.unpack("<I", struct.pack("<f", math.sqrt(operand)))
            elif op == 17 and s == 16 and fn == 5: f[sh] = f[d] & 0x7fffffff
            elif op == 17 and s == 16 and fn == 6: f[sh] = f[d]
            elif op == 17 and s == 16 and fn == 7: f[sh] = f[d] ^ 0x80000000
            elif op == 17 and s == 16 and fn in (50, 52, 54):
                # Inputs constrained to normal finite words and signed zeros.
                left, right = struct.unpack("<ff", struct.pack("<II", f[d], f[t]))
                equal = (left == right, left < right, left <= right)[(fn-50)//2]
            elif op == 17 and s == 8 and t in (0, 1, 2, 3):
                if equal == bool(t & 1): following = here+4+imm*4
                elif t & 2: pc, following = following, following+4
            elif op in (26, 27, 34, 38, 42, 44, 45, 46):
                # Little-endian LWL/LWR, SWL/SWR and doubleword equivalents.
                width = 8 if op in (26, 27, 44, 45) else 4
                left = op in (26, 34, 42, 44)
                start = a - a%width if left else a
                size = a%width+1 if left else width-a%width
                shift = (width-size)*8 if left else 0
                if op >= 42:
                    self.store(start, y >> shift, size)
                else:
                    mask = ((1 << (8*size))-1) << shift
                    r[t] = signed((y & ~mask) | self.read(start, size) << shift, width*8)
            elif op == 30: r[t] = signed(self.read(a, 16), 64)
            elif op == 31: self.store(a, y & MASK64, 16)
            elif op == 32: r[t] = signed(self.read(a, 1), 8)
            elif op == 33: r[t] = signed(self.read(a, 2), 16)
            elif op == 35: r[t] = signed(self.read(a))
            elif op == 36: r[t] = self.read(a, 1)
            elif op == 37: r[t] = self.read(a, 2)
            elif op == 40: self.store(a, y, 1)
            elif op == 41: self.store(a, y, 2)
            elif op == 43: self.store(a, y)
            elif op == 49: f[t] = self.read(a)
            elif op == 55: r[t] = signed(self.read(a, 8), 64)
            elif op == 57: self.store(a, f[t])
            elif op == 63: self.store(a, y, 8)
            else: raise AssertionError(f"unsupported word {w:#x} at {here:#x}")
            r[0] = 0
        raise AssertionError("frame test step budget exhausted")
