"""Compare memory-card decisions with the linked MCERR word stream, no real I/O."""
import ctypes as c
import hashlib
import itertools
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASE, SP, WINDOW, END = 0xA00000, 0x180000, 0x200000, 0xDEAD
ID = BASE + 0x9120
STATE = (WINDOW + 0x1A8, WINDOW + 0x1AC, WINDOW + 0x1B0)
SET_ID, GET_ID, COMPARE, DRAW = 0xA03360, 0xA03370, 0xA03380, 0xA02A10
STATUS, READ, WRITE, TIMER, PRINT = 0x8035C8, 0x804398, 0x804528, 0x8047F8, 0x131470
MASK = (1 << 64) - 1
I, Q, P, BYTES = c.c_int32, c.c_uint64, c.c_void_p, c.POINTER(c.c_uint8)
Status = c.CFUNCTYPE(I, P, c.POINTER(I))
Transfer = c.CFUNCTYPE(I, P, c.c_char_p, BYTES, I)
Timer = c.CFUNCTYPE(Q, P)


class Session(c.Structure):
    _fields_ = [('id', Q), ('field', c.c_uint32), ('state', c.c_uint32), ('ticks', c.c_uint32)]


class Hooks(c.Structure):
    _fields_ = [('context', P), ('status', Status), ('read', Transfer),
                ('write', Transfer), ('time', Timer)]


def linked_module():
    elf = (ROOT / 'analysis/Frontiers.elf').read_bytes()
    ph, = struct.unpack_from('<I', elf, 28)
    stride, count = struct.unpack_from('<HH', elf, 42)
    segments = [struct.unpack_from('<8I', elf, ph + i * stride) for i in range(count)]
    load, = [seg for seg in segments if seg[0] == 1 and seg[2] == BASE]
    data = elf[load[1]:load[1] + load[4]]
    if hashlib.sha256(data).hexdigest() != 'dce490270a49078208c463853b74d081f240148ac6fc76718ffc35443b6d0cdb':
        raise ValueError('Unexpected MCERR link')
    return data


def execute(module, visited, entry, session, status=0, result=8, payload=0, value=0, time=0):
    """Interpret 70 original words with branch delay and likely-slot annulment."""
    r = [0] * 32
    r[4], r[20], r[29], r[31] = payload, WINDOW, SP, END
    mem = {ID: session.id, STATE[0]: session.field, STATE[1]: session.state, STATE[2]: session.ticks}
    calls = []
    pc, nxt = entry, entry + 4
    for _ in range(100):
        if pc in (END, 0xA02AA0):
            if r[29] != SP or (entry == DRAW) != (pc == 0xA02AA0):
                raise ValueError('Bad return')
            return r[2] & MASK, (mem[ID], *(mem[k] for k in STATE)), calls
        if pc in (STATUS, READ, WRITE, TIMER, PRINT):
            if pc == STATUS:
                if r[4] not in (0, SP + 0xC10):
                    raise ValueError('Unexpected status argument')
                calls.append(('status', bool(r[4])))
                if r[4]:
                    mem[r[4]] = value
                r[2] = status
            elif pc == TIMER:
                calls.append(('timer',))
                r[2] = time
            elif pc == PRINT:
                if r[4] != BASE + 0x88C8 or (r[5] & MASK) != mem[ID]:
                    raise ValueError('Unexpected diagnostic arguments')
                r[2] = 0
            else:
                name = module[r[4] - BASE:].split(b'\0', 1)[0]
                if pc == READ:
                    calls.append(('read', name, r[6]))
                    if result >= 8:
                        mem[r[5]] = payload
                else:
                    calls.append(('write', name, r[6], mem[r[5]].to_bytes(8, 'little'), mem[ID]))
                r[2] = result
            pc, nxt = r[31], r[31] + 4
            continue
        at = pc
        if not (DRAW <= at < 0xA02AA0 or 0xA002B0 <= at < 0xA002C0 or
                SET_ID <= at < SET_ID + 12 or GET_ID <= at < GET_ID + 12 or COMPARE <= at < 0xA033E0):
            raise ValueError(f'Unexpected PC {at:#x}')
        visited.add(at)
        w, = struct.unpack_from('<I', module, at - BASE)
        pc, nxt = nxt, nxt + 4
        op, s, t, d, fn = w >> 26, w >> 21 & 31, w >> 16 & 31, w >> 11 & 31, w & 63
        x, y, imm = r[s], r[t], c.c_int16(w).value
        address = (x + imm) & 0xFFFFFFFF
        if w == 0:
            pass
        elif op == 0 and fn == 8:
            nxt = x
        elif op == 0 and fn == 45:
            r[d] = c.c_int64(x + y).value
        elif op == 0 and fn == 38:
            r[d] = (x ^ y) & MASK
        elif op == 0 and fn == 11:
            if y:
                r[d] = x
        elif op == 3:
            r[31], nxt = at + 8, (w & 0x3FFFFFF) << 2
        elif op in (4, 5, 21) or (op == 1 and t == 1):
            taken = (x >= 0) if op == 1 else (x == y) == (op == 4)
            if taken:
                nxt = at + 4 + imm * 4
            elif op == 21:  # BNEL, nullify delay slot
                pc, nxt = nxt, nxt + 4
        elif op == 9:
            r[t] = I(address).value
        elif op == 10:
            r[t] = int(x < imm)
        elif op == 15:
            r[t] = I(w << 16).value
        elif op in (30, 35, 55):  # LQ (RA only), LW, LD
            if op == 30 and (address != SP - 16 or t != 31):
                raise ValueError('Unexpected LQ')
            r[t] = I(mem[address]).value if op == 35 else c.c_int64(mem[address]).value
        elif op in (31, 43, 63):  # SQ, SW, SD
            if op == 31 and (address != SP - 16 or t != 31):
                raise ValueError('Unexpected SQ')
            if address not in (*STATE, ID, SP - 16, SP + 0xC18):
                raise ValueError('Unexpected write')
            mem[address] = y & (0xFFFFFFFF if op == 43 else MASK)
        else:
            raise ValueError(f'Unsupported word {w:08x} at {at:08x}')
        r[0] = 0
    raise RuntimeError('Instruction limit')


class TestMemcard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = linked_module()
        cls.visited, cls.cases = set(), 0
        compiler = os.getenv('CC') or shutil.which('clang') or shutil.which('cc') or r'C:\msys64\mingw64\bin\clang.exe'
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        out = Path(tmp.name) / ('mc.dll' if os.name == 'nt' else 'mc.so')
        flag = '-Wl,--export-all-symbols' if os.name == 'nt' else '-fPIC'
        subprocess.run([compiler, '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-pedantic',
                        '-shared', flag, '-Iinclude', 'src/eqoa_memcard.c', '-o', str(out)], cwd=ROOT, check=True)
        cls.lib = c.CDLL(str(out))
        if os.name == 'nt':
            import _ctypes
            cls.addClassCleanup(_ctypes.FreeLibrary, cls.lib._handle)
        for name, result, *params in [('set_id', None, Q), ('get_id', Q),
                                      ('same_session', I, c.POINTER(Hooks)),
                                      ('session_frame', None, c.POINTER(Hooks))]:
            fn = getattr(cls.lib, 'eqoa_mc_' + name)
            fn.restype, fn.argtypes = result, [c.POINTER(Session), *params]

    @classmethod
    def tearDownClass(cls):
        print(f'\nMCERR: {cls.cases} cases, {len(cls.visited)} distinct instruction words')

    def test_set_get(self):
        for payload in (0, 1, 1 << 32, 1 << 63, 0xFEDCBA9876543210, MASK):
            state = Session(payload ^ MASK, 7, 4, 1)
            _, expected, _ = execute(self.module, self.visited, SET_ID, state, payload=payload)
            self.lib.eqoa_mc_set_id(state, payload)
            self.assertEqual((state.id, state.field, state.state, state.ticks), expected)
            value, _, _ = execute(self.module, self.visited, GET_ID, state)
            self.assertEqual(self.lib.eqoa_mc_get_id(state), value)
            type(self).cases += 2

    def compare(self, entry, state, status=0, result=8, payload=0, value=0, time=0):
        result_ee, expected, calls = execute(self.module, self.visited, entry, state,
                                             status, result, payload, value, time)
        got = []

        def poll(_, pointer):
            got.append(('status', bool(pointer)))
            if pointer:
                pointer[0] = value
            return status

        def read(_, name, buf, length):
            got.append(('read', name, length))
            data = payload.to_bytes(8, 'little')
            c.memmove(buf, data, max(0, min(length, result, 8)))
            return result

        def write(_, name, buf, length):
            got.append(('write', name, length, bytes(buf[:min(length, 8)]), state.id))
            return result

        def timer(_):
            got.append(('timer',))
            return time

        hooks = Hooks(None, Status(poll), Transfer(read), Transfer(write), Timer(timer))
        if entry == DRAW:
            self.lib.eqoa_mc_session_frame(state, hooks)
        else:
            self.assertEqual(self.lib.eqoa_mc_same_session(state, hooks), I(result_ee).value)
        self.assertEqual(calls, got)
        self.assertEqual((state.id, state.field, state.state, state.ticks), expected)
        type(self).cases += 1

    def test_compare(self):
        for key, diff, count in itertools.product((0, MASK, 0x0102030405060708),
                (0, 1, 1 << 32, 1 << 63, MASK), (-2147483648, -2, -1, *range(10), 2147483647)):
            self.compare(COMPARE, Session(key, 3, 7, 1), result=count, payload=key ^ diff)
        for status in (-1, 1, 2, 3, 4, 5):
            self.compare(COMPARE, Session(), status=status)

    def test_window_slice(self):
        for value, time, result in itertools.product((-2147483648, -1, 0, 1, 2147483647),
                (0, 1 << 32, 1 << 63, MASK), (-2, -1, 0, 1, 8)):
            self.compare(DRAW, Session(0x5EED, 8, 12, 0), result=result, value=value, time=time)
        for ticks, status in itertools.product((0, 1, 2, 0x7FFFFFFF, 0xFFFFFFFF), (-1, 0, 1, 2, 3, 4, 5)):
            self.compare(DRAW, Session(0x5EED, 8, 12, ticks), status=status)


if __name__ == '__main__':
    unittest.main()
