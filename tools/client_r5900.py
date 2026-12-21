"""Restricted instruction oracle for tests/test_client_actions.py.

Runs only the listed SUPPORT functions. No BIOS, system calls or PS2 runtime.
The caller supplies memory and the one external call, SetAnimation.
"""
import hashlib
from pathlib import Path
import struct

BASE = 0x800000  # synthetic, consistent with the earlier Ghidra project
STACK = 0x200000
RETURN = 0x300000
SET_ANIMATION = BASE + 0x3F078
MASK32, MASK64 = (1 << 32) - 1, (1 << 64) - 1
SUPPORT = Path(__file__).resolve().parents[1] / 'analysis/modules/SUPPORT.REL'
SHA256 = '8940ab3962f6a6ab643d061b3504e28fc656451fa03c4d639a0e9681a0900cb5'

# REL offset -> (instruction bytes excluding padding, retained symbol stem)
BODIES = {
    0x08538: (64, 'VIHashResourceID'),
    0x3DA70: (172, 'SetAction'),
    0x3DB20: (316, 'SetAttackAction'),
    0x3DC60: (316, 'SetAttackAltAction'),
    0x3DDA0: (180, 'SetLocomotion'),
    0x3DE58: (72, 'IsActionComplete'),
    0x3EF60: (44, 'SetWeaponTrail'),
    0x414C0: (1224, 'SetDefaultEntries'),
    0x41CF8: (488, 'SetAnimPriorities'),
    0x41EE0: (320, 'SetAnimSoundChannels'),
    0x44650: (20, 'GetItemAttackType'),
    0x44668: (28, 'ItemHasProjectile'),
    0x44688: (20, 'GetItemProjectile'),
    0x446A0: (8, 'IsDead'),
    0x627E8: (80, 'FindTrigger'),
    0x62838: (20, 'HasTripped'),
    0x62850: (24, 'ResetTrigger'),
    0x63458: (32, 'IsPlaybackStopped'),
    0x82B00: (28, 'GetActorSpritePtr'),
    0x92670: (544, 'NewPlayAttack'),
}


def signed(value, bits=32):
    sign = 1 << (bits - 1)
    return ((value & (2 * sign - 1)) ^ sign) - sign


class SupportCode:
    def __init__(self, path=SUPPORT):
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != SHA256:
            raise ValueError(f'Unexpected SUPPORT image: {path}')
        rel, nr, sym, ns = struct.unpack_from('<4I', raw, 4)
        names = {}
        for p in range(sym, sym + 12 * ns, 12):
            ptr, off, flags = struct.unpack_from('<3I', raw, p)
            if flags >> 16 == 2:
                names[off] = raw[ptr:raw.index(0, ptr)].decode('ascii').split('__')[0]
        for offset, (_, stem) in BODIES.items():
            if names.get(offset) != stem:
                raise ValueError(f'Unexpected symbol at {offset:#x}')
        if names[SET_ANIMATION - BASE] != 'SetAnimation':
            raise ValueError('Expected animation dependency missing')

        code = {p for off, (size, _) in BODIES.items() for p in range(off, off + size, 4)}
        tables = {p for t in (0x106BB0, 0x106BE0) for p in range(t, t + 44, 4)}
        tables.update(range(0x106C70, 0x106C70 + 66 * 4, 4))
        image = bytearray(raw)
        self.relocated = set()
        for p in range(rel, rel + 12 * nr, 12):
            dest, kind, addend = struct.unpack_from('<3I', raw, p)
            if dest not in code and dest not in tables:
                continue
            # High 24 bits must be zero (module-local) in this slice.
            word, = struct.unpack_from('<I', raw, dest)
            value = BASE + addend
            if kind == 2 and dest in tables:
                patched = value
            elif kind == 4 and word >> 26 == 3:
                patched = (word & 0xFC000000) | (value >> 2)
            elif kind == 5 and word >> 26 == 15:
                patched = (word & 0xFFFF0000) | ((value + 0x8000) >> 16)
            elif kind == 6 and word >> 26 == 9:
                patched = (word & 0xFFFF0000) | (value & 0xFFFF)
            else:
                raise ValueError(f'Unexpected relocation {kind:#x} at {dest:#x}')
            struct.pack_into('<I', image, dest, patched)
            self.relocated.add(dest)
        if not tables <= self.relocated:
            raise ValueError('Incomplete jump table')
        self.words = {BASE + p: struct.unpack_from('<I', image, p)[0] for p in code}
        data = [*tables, *range(0x107CD0, 0x107D10, 4)]
        self.constants = {BASE + p + i: image[p + i] for p in data for i in range(4)}
        self.visited = set()
        self.steps = 0


def put(memory, address, value, size=4):
    for i in range(size):
        memory[address + i] = (value >> (8 * i)) & 255


def load(memory, address, size=4):
    return sum(memory[address + i] << (8 * i) for i in range(size))


class Machine:
    """Little-endian, fail closed on unmapped memory and unhandled instructions.

    Scalar values use signed low 64 bits. SQ/LQ spill 16 bytes with zero
    upper halves. No observed operation consumes the upper halves.
    """
    def __init__(self, image, fields, set_animation=None):
        self.image = image
        self.fields = fields
        self.stack = {}
        self.set_animation = set_animation

    def _segment(self, address):
        if STACK - 256 <= address < STACK:
            return self.stack
        if address >= BASE:
            return self.image.constants
        return self.fields

    def _store(self, address, value, size):
        memory = self._segment(address)
        if memory is self.image.constants or (memory is self.fields and
                any(address + i not in memory for i in range(size))):
            raise ValueError(f'Unmapped write at {address:#x}')
        put(memory, address, value, size)

    def run(self, offset, *args):
        if offset not in BODIES:
            raise ValueError(f'Unknown entry {offset:#x}')
        r = [0] * 32
        r[4:4 + len(args)] = map(signed, args)
        r[16:20] = [0x10000 + n for n in range(4)]
        r[29], r[31] = STACK, RETURN
        f = [0] * 32
        pc, following = BASE + offset, BASE + offset + 4
        for _ in range(8192):
            if pc == RETURN:
                if r[29] != STACK or r[16:20] != [0x10000 + n for n in range(4)]:
                    raise ValueError('Stack or saved registers not restored')
                return r[2] & MASK32
            if pc == SET_ANIMATION and self.set_animation is not None:
                r[2] = signed(self.set_animation(*r[4:8]))
                pc, following = r[31], r[31] + 4
                continue

            here = pc
            w = self.image.words[here]
            self.image.visited.add(here)
            self.image.steps += 1
            # Move to the delay slot first. Ordinary branches replace only
            # its successor. A failed likely branch skips the slot itself.
            pc, following = following, following + 4
            op = w >> 26
            s, t, d = w >> 21 & 31, w >> 16 & 31, w >> 11 & 31
            x, y = r[s], r[t]
            imm, sh, fn = signed(w, 16), w >> 6 & 31, w & 63
            address = (x + imm) & MASK32
            if op == 0 and fn == 0:       # sll, nop
                r[d] = signed(y << sh)
            elif op == 0 and fn == 3:     # sra
                r[d] = signed(y) >> sh
            elif op == 0 and fn == 8:     # jr
                following = x
            elif op == 0 and fn == 10:    # movz
                if y == 0:
                    r[d] = x
            elif op == 0 and fn == 24:    # EE three-operand mult, HI/LO unused
                r[d] = signed(signed(x) * signed(y))
            elif op == 0 and fn == 33:    # addu
                r[d] = signed(x + y)
            elif op == 0 and fn == 39:    # nor
                r[d] = ~(x | y)
            elif op == 0 and fn == 42:    # slt
                r[d] = int(x < y)
            elif op == 0 and fn == 43:    # sltu
                r[d] = int((x & MASK64) < (y & MASK64))
            elif op == 0 and fn == 45:    # daddu
                r[d] = signed(x + y, 64)
            elif op == 3:                 # jal
                r[31] = here + 8
                following = ((here + 4) & 0xF0000000) | ((w & 0x3FFFFFF) << 2)
            elif op in (4, 5, 6, 20, 21) or (op == 1 and t == 3):
                # beq, bne, blez, beql, bnel, bgezl
                taken = {4: x == y, 5: x != y, 6: x <= 0,
                         20: x == y, 21: x != y, 1: x >= 0}[op]
                if taken:
                    following = here + 4 + imm * 4
                elif op in (1, 20, 21):
                    pc, following = following, following + 4
            elif op == 9:                 # addiu
                r[t] = signed(x + imm)
            elif op == 10:                # slti
                r[t] = int(x < imm)
            elif op == 11:                # sltiu
                r[t] = int((x & MASK64) < (imm & MASK64))
            elif op == 14:                # xori
                r[t] = x ^ (w & 0xFFFF)
            elif op == 15:                # lui
                r[t] = signed(imm << 16)
            elif op == 17 and s == 4:     # mtc1
                f[d] = y & MASK32
            elif w == 0x46010002:         # mul.s f0,f0,f1 (exact halving only)
                if f[1] != 0x3F000000 or not 2 <= (f[0] >> 23 & 255) < 255:
                    raise ValueError('Unsupported EE floating-point inputs')
                f[0] -= 1 << 23
            elif op in (26, 27, 44, 45):  # ldl, ldr, sdl, sdr
                left = op in (26, 44)
                start = (address & ~7) if left else address
                size = (address & 7) + 1 if left else 8 - (address & 7)
                shift = (8 - size) * 8 if left else 0
                if op in (44, 45):
                    self._store(start, y >> shift, size)
                else:
                    mask = ((1 << (size * 8)) - 1) << shift
                    bits = load(self._segment(start), start, size)
                    r[t] = signed((y & ~mask) | (bits << shift), 64)
            elif op in (30, 31):          # lq, sq, aligned stack spills
                if address % 16 or self._segment(address) is not self.stack:
                    raise ValueError('Unexpected quadword access')
                if op == 30:
                    r[t] = signed(load(self.stack, address, 16), 64)
                else:
                    self._store(address, y & MASK64, 16)
            elif op in (32, 36):          # lb, lbu
                byte = self._segment(address)[address]
                r[t] = signed(byte, 8) if op == 32 else byte
            elif op in (35, 43, 49, 57):  # lw, sw, lwc1, swc1
                if address % 4:
                    raise ValueError('Unaligned word access')
                if op == 35:
                    r[t] = signed(load(self._segment(address), address))
                elif op == 49:
                    f[t] = load(self._segment(address), address)
                else:
                    self._store(address, y if op == 43 else f[t], 4)
            else:
                raise ValueError(f'Unsupported instruction {w:08x} at {here:#x}')
            r[0] = 0
        raise RuntimeError('Instruction budget exceeded')
