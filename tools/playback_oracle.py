"""Instruction-level reference for tests/test_set_animation.py.

Only the linked SetAnimation, trigger setup, hash, search and reset ranges
are executable. The host supplies replies for eleven external calls.
"""
from hashlib import sha256
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]
BASE = 0x800000
ENTRY, END = 0x83F078, 0x83F788
SPRITE, TRIGGERS, SCENE, SP, RETURN = 0x1000, 0x3000, 0x5000, 0x8000, 0xA000
PREVIOUS, CURRENT, DEADLINE = SPRITE + 0x116C, SPRITE + 0x118C, SPRITE + 0x11B0
GLOBAL = 0x8FCE90
MASK = (1 << 64) - 1
RANGES = ((ENTRY, END), (0x844420, 0x84454C), (0x8084F8, 0x808538),
          (0x8627E8, 0x862838), (0x862850, 0x862868))


def sx(n, bits=32):
    top = 1 << (bits - 1)
    return (n & (top - 1)) - (n & top)


def linked_support():
    elf = (ROOT / 'analysis/Frontiers.elf').read_bytes()
    ph, = struct.unpack_from('<I', elf, 28)
    size, n = struct.unpack_from('<HH', elf, 42)
    loads = [struct.unpack_from('<8I', elf, ph + i * size) for i in range(n)]
    load, = [s for s in loads if s[0] == 1 and s[2] == BASE]
    data = elf[load[1]:load[1] + load[4]]
    if sha256(data).hexdigest() != 'da03fc4786be418963e9b72c0e1a8daf7b1e39c8b5d58fd2dd26cc0f33d49533':
        raise ValueError('Unexpected linked SUPPORT segment')
    if data[0x84F8:0x8538] != data[0x8538:0x8578]:
        raise ValueError('Hash functions differ')
    return data


def external(pc, regs, f12, reply):
    """Validate EE argument registers before passing a service call to the fixture."""
    this, a1, a2, a3, t0 = regs[4:9]
    if pc == 0x131EF8:
        return reply('random')
    if pc == 0x87E140 and this == SCENE:
        return reply('get_time')
    if this != SPRITE:
        raise ValueError(f'Unexpected this pointer at {pc:#x}')
    if pc == 0x863458:
        return reply('is_stopped', a1)
    if pc == 0x862C70 and a3 == SCENE:
        return reply('add', a1, a2, f12)
    if pc == 0x862F58 and t0 == SCENE:
        return reply('add_interpolated', a1, a2, f12, a3)
    if pc == 0x862FC0 and t0 == SCENE:
        return reply('add_synced', a1, a2, a3)
    if a2 == SCENE:
        name = {0x863478: 'blend_complete', 0x8632D8: 'freeze', 0x863090: 'erase',
                0x863208: 'stop', 0x83F788: 'set_item_action'}.get(pc)
        if name:
            return reply(name, a1)
    raise ValueError(f'Unhandled external call or wrong scene at {pc:#x}')


class PlaybackOracle:
    def __init__(self):
        self.module = bytearray(linked_support())
        self.words = {pc: struct.unpack_from('<I', self.module, pc - BASE)[0]
                      for lo, hi in RANGES for pc in range(lo, hi, 4)}
        self.visited, self.steps = set(), 0
        # Run the actual global constructor up to the last particle-ID store.
        self._run(bytearray(SP), 0x844420, 0x84454C, (1, 0xFFFF), None)
        self.trigger_ids = struct.unpack_from('<12I', self.module, GLOBAL - BASE)[::2]
        self.trigger_ids += struct.unpack_from('<12I', self.module, GLOBAL - BASE + 48)[::2]

    def invoke(self, memory, slot, channel, reply):
        return self._run(memory, ENTRY, RETURN, (SPRITE, slot, channel, SCENE), reply)

    def _run(self, ram, entry, done, args, reply):
        r = [0] * 32
        r[4:4 + len(args)] = args
        r[29], r[31] = SP, RETURN
        f12 = hi = None
        pc, after = entry, entry + 4
        for _ in range(10000):
            if pc == done:
                if entry == ENTRY and r[29] != SP:
                    raise ValueError('Stack not restored')
                return r[2]
            if pc not in self.words:
                if reply is None:
                    raise ValueError(f'Unexpected constructor call {pc:#x}')
                r[2] = external(pc, r, f12, reply)
                pc, after = r[31], r[31] + 4
                continue
            w = self.words[pc]
            self.visited.add(pc)
            self.steps += 1
            at, pc, after = pc, after, after + 4
            op, s, t, d = w >> 26, w >> 21 & 31, w >> 16 & 31, w >> 11 & 31
            fn, sh, imm = w & 63, w >> 6 & 31, sx(w, 16)
            x, y = r[s], r[t]
            addr = (x + imm) & 0xFFFFFFFF
            if op == 0 and fn == 0:
                r[d] = sx(y << sh)
            elif op == 0 and fn == 3:
                r[d] = sx(y) >> sh
            elif op == 0 and fn == 8:
                after = x
            elif op == 0 and fn in (10, 11):
                if (y == 0) == (fn == 10):
                    r[d] = x
            elif op == 0 and fn == 16:   # mfhi
                r[d] = hi
            elif op == 0 and fn == 24:   # EE mult with rd
                product = sx(x) * sx(y)
                r[d], hi = sx(product), sx(product >> 32)
            elif op == 0 and fn == 26:   # signed div, only remainder consumed
                hi = (abs(sx(x)) % abs(sx(y))) * (-1 if sx(x) < 0 else 1)
            elif op == 0 and fn == 33:
                r[d] = sx(x + y)
            elif op == 0 and fn == 42:
                r[d] = int(x < y)
            elif op == 0 and fn in (45, 47):
                r[d] = sx(x + y if fn == 45 else x - y, 64)
            elif op == 3:
                r[31], after = at + 8, (w & 0x3FFFFFF) << 2
            elif op in (4, 5, 6, 20, 21) or (op == 1 and t in (0, 3)):
                take = {4: x == y, 5: x != y, 6: x <= 0, 20: x == y, 21: x != y,
                        1: x < 0 if t == 0 else x >= 0}[op]
                if take:
                    after = at + 4 + imm * 4
                elif op in (20, 21) or (op == 1 and t == 3):
                    pc, after = after, after + 4
            elif op in (9, 25):
                r[t] = sx(x + imm, 32 if op == 9 else 64)
            elif op == 10:
                r[t] = int(x < imm)
            elif op == 11:
                r[t] = int((x & MASK) < (imm & MASK))
            elif op == 13:
                r[t] = x | (w & 0xFFFF)
            elif op == 15:
                r[t] = sx(imm << 16)
            elif op in (26, 27, 44, 45):  # LDL/LDR/SDL/SDR
                left = op in (26, 44)
                start = addr & ~7 if left else addr
                size = (addr & 7) + 1 if left else 8 - (addr & 7)
                shift = 8 * (8 - size) if left else 0
                if not PREVIOUS <= start < CURRENT + 32:
                    raise ValueError('Unexpected unaligned access')
                if op in (26, 27):
                    mask = ((1 << (size * 8)) - 1) << shift
                    bits = int.from_bytes(ram[start:start + size], 'little') << shift
                    r[t] = sx((y & ~mask) | bits, 64)
                else:
                    ram[start:start + size] = ((y & MASK) >> shift).to_bytes(8, 'little')[:size]
            elif op in (30, 31):          # LQ/SQ scalar spill, high lanes unused
                if addr % 16 or not SP - 0xC0 <= addr < SP:
                    raise ValueError('Unexpected spill address')
                if op == 30:
                    r[t], = struct.unpack_from('<q', ram, addr)
                else:
                    struct.pack_into('<QQ', ram, addr, y & MASK, 0)
            elif op in (32, 36):
                if not 0x906DD8 <= addr < 0x906EB8:
                    raise ValueError('Unexpected string address')
                byte = self.module[addr - BASE]
                r[t] = sx(byte, 8) if op == 32 else byte
            elif op in (35, 43, 49, 55, 63):
                if addr % (8 if op in (55, 63) else 4):
                    raise ValueError('Unaligned access')
                if GLOBAL <= addr < GLOBAL + 96:
                    buf, pos = self.module, addr - BASE
                    if op != (43 if reply is None else 35):
                        raise ValueError('Unexpected constructor global operation')
                elif (SPRITE <= addr < SPRITE + 0x11C0 or TRIGGERS <= addr < TRIGGERS + 0x400
                      or SP - 0xC0 <= addr < SP):
                    buf, pos = ram, addr
                else:
                    raise ValueError(f'Unmapped address {addr:#x}')
                if op in (35, 55):
                    r[t], = struct.unpack_from('<i' if op == 35 else '<q', buf, pos)
                elif op == 49 and t == 12:
                    f12, = struct.unpack_from('<I', buf, pos)
                elif op == 43:
                    struct.pack_into('<I', buf, pos, y & 0xFFFFFFFF)
                elif op == 63:
                    struct.pack_into('<Q', buf, pos, y & MASK)
                else:
                    raise ValueError('Unexpected floating register')
            else:
                raise ValueError(f'Unsupported word {w:#x} at {at:#x}')
            r[0] = 0
        raise RuntimeError('Execution bound exceeded')
