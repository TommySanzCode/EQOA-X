"""Differential tests of a small EE control-flow slice with scripted dependencies."""
import ctypes as c
import itertools
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
I, U, P = c.c_int32, c.c_uint32, c.c_void_p
MASK = 0xffffffff
SP, SELF = 0x1000000, 0x1000010
STOP, RESULT = SELF+0x5c, SELF+0x4f12c


class Life(c.Structure):
    _fields_ = [('stop', U), ('result', I)]


Action = c.CFUNCTYPE(None, P, c.POINTER(Life))
Init = c.CFUNCTYPE(I, P, c.POINTER(Life), c.c_char_p, c.c_char_p)
Destroy = c.CFUNCTYPE(None, P, c.POINTER(Life), I)


class Hooks(c.Structure):
    _fields_ = [('context', P), ('construct', Action), ('init', Init), ('frame', Action),
                ('close', Action), ('destroy', Destroy)]


def words():
    data = (ROOT/'analysis/Frontiers.elf').read_bytes()
    phoff, = struct.unpack_from('<I', data, 28)
    stride, n = struct.unpack_from('<HH',data,42)
    segments = [struct.unpack_from('<8I',data,phoff+i*stride) for i in range(n)]
    code = {}
    # Include the assertion branch and its infinite back edge, but abstract
    # console formatting, printing and unrelated prologues.
    for lo,hi in [(0x51259c,0x512658),(0x40e398,0x40e3a4),(0x40d8c8,0x40d8e8),
                  (0x1005d0,0x1005e8),(0x800444,0x80044c),(0x8003f8,0x800414)]:
        seg, = [s for s in segments if s[2] <= lo < hi <= s[2]+s[4]]
        for a in range(lo,hi,4):
            code[a] = struct.unpack_from('<I',data,seg[1]+a-seg[2])[0]
    return code


def execute(code, entry, initial, steps, status, close_result):
    """Run only the listed scalar instructions. A branch sets next-after-delay."""
    r = [0]*32
    r[4],r[16],r[17],r[18],r[29],r[31] = SELF,0x540000,0x2222,0x1111,SP,0xdead
    mem = {STOP: initial, RESULT: 31}
    log = []
    pc, after = entry, entry+4
    frame = 0
    visits = 0
    for _ in range(400):
        if pc in (0x1005e8,0x10063c,0x100680,0xdead):
            return pc, log, mem, r[2]
        if pc == 0x512658:
            pc, after = 0x1005d0,0x1005d4
        if pc == 0x800418:
            pc,after = 0x800444,0x800448
        if pc == 0x80044c:
            pc,after = 0x8003f8,0x8003fc
        if pc == 0x8003f8:
            visits += 1
            if visits == 2:
                return pc,log,mem,None
        if pc in (0x40ad18,0x40b500,0x413270,0x40cd50,0x40dcb8,0x800478):
            if pc != 0x800478 and r[4] != SELF:
                raise ValueError('Incorrect client address')
            if pc == 0x40ad18:
                log.append('construct')
            elif pc == 0x40b500:
                if (r[6],r[8],mem[SP]) != (0x1111,0x2222,1):
                    raise ValueError('Unexpected init inputs')
                log.append('init')
                r[2] = status & MASK
            elif pc == 0x413270:
                log.append('frame')
                frame += 1
                if frame == steps:
                    mem[STOP] = 1
            elif pc == 0x40cd50:
                log.append('close')
                mem[RESULT] = close_result & MASK
            elif pc == 0x40dcb8:
                log.append(('destroy',r[5]))
                mem[RESULT] = 19
            pc,after = r[31],r[31]+4
            continue
        at = pc
        w = code[pc]
        pc,after = after,after+4
        op,rs,rt,rd = w>>26,w>>21&31,w>>16&31,w>>11&31
        a,b = r[rs],r[rt]
        imm = c.c_int16(w).value
        addr = (a+imm)&MASK
        # The assertion helper's prologue/stack spills are outside this
        # projection, including SWC1 f18 in its predicate delay slot.
        if w == 0 or (at == 0x800448 and w == 0xe7b2104c):
            pass
        elif op == 0 and w&63 in (33,45):
            r[rd] = (a+b)&MASK
        elif op == 0 and w&63 == 8:
            after = a
        elif op == 3:
            r[31] = at+8
            after = (w&0x3ffffff)*4
        elif op in (4,5):
            if (a==b) == (op==4):
                after = at+4+4*imm
        elif op == 9:
            r[rt] = addr
        elif op == 11:
            r[rt] = int(a < (imm&MASK))
        elif op == 13:
            r[rt] = a | (w&0xffff)
        elif op == 14:
            r[rt] = a ^ (w&0xffff)
        elif op == 15:
            r[rt] = w<<16 & MASK
        elif op == 35:
            r[rt] = mem[addr]
        elif op == 43:
            mem[addr] = b
        else:
            raise ValueError(f'Unimplemented {at:x} {w:x}')
        r[0] = 0
    raise ValueError('Unexpected infinite loop')


class LifeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code = words()
        cc = os.environ.get('CC') or shutil.which('clang') or shutil.which('cc') or r'C:\msys64\mingw64\bin\clang.exe'
        cls.tmp = tempfile.TemporaryDirectory()
        path = Path(cls.tmp.name)/('life.dll' if os.name=='nt' else 'life.so')
        switch = '-Wl,--export-all-symbols' if os.name=='nt' else '-fPIC'
        subprocess.run([cc, '-O2','-std=c11','-Wall','-Wextra','-pedantic','-Werror','-shared',switch,
                        '-Iinclude','src/eqoa_lifecycle.c','-o',str(path)],cwd=ROOT,check=True)
        cls.lib = c.CDLL(str(path))
        cls.lib.eqoa_continue_word.argtypes = [c.POINTER(Life)]
        cls.lib.eqoa_continue_word.restype = U
        cls.lib.eqoa_request_restart.argtypes = [c.POINTER(Life)]
        cls.lib.eqoa_request_restart.restype = None
        cls.lib.eqoa_run_lifecycle.argtypes = [c.POINTER(Life),c.POINTER(Hooks),c.c_char_p,c.c_char_p]
        cls.lib.eqoa_run_lifecycle.restype = I

    @classmethod
    def tearDownClass(cls):
        if os.name=='nt':
            import _ctypes
            _ctypes.FreeLibrary(cls.lib._handle)
        cls.tmp.cleanup()

    def test_leaf_words(self):
        for initial in [0,1,2,3,0x80000000,MASK]:
            client = Life(initial,31)
            value = execute(self.code,0x40e398,initial,0,0,0)[3]
            self.assertEqual(self.lib.eqoa_continue_word(c.byref(client)), value)
            self.lib.eqoa_request_restart(c.byref(client))
            mem = execute(self.code,0x40d8c8,initial,0,0,0)[2]
            self.assertEqual((client.stop,client.result&MASK),(mem[STOP],mem[RESULT]))

    def test_entry_and_launcher(self):
        labels = [0x1005e8,0x10063c,0x100680,0x8003f8]
        for initial,steps,status,result in itertools.product([0,1,2,MASK],[1,4,9],[0,-1,5],[-1,0,2,-2147483648]):
            expected,log,mem,_ = execute(self.code,0x51259c,initial,steps,status,result)
            self.assertEqual((mem[0x8e4f04],mem[0x8e4f08]), (0x53faf8,52))
            got = []
            def init(_,ptr,first,second):
                got.append('init' if (first,second)==(b'a',b'b') else 'bad args')
                return status
            def frame(_,ptr):
                got.append('frame')
                if got.count('frame') >= steps:
                    ptr.contents.stop = 1
            def close(_,ptr):
                got.append('close')
                ptr.contents.result = result
            def destroy(_,ptr,mode):
                got.append(('destroy',mode))
                ptr.contents.result = 19
            hooks = Hooks(None,Action(lambda *_: got.append('construct')), Init(init),
                          Action(frame),Action(close),Destroy(destroy))
            client = Life(initial,31)
            dest = self.lib.eqoa_run_lifecycle(c.byref(client),c.byref(hooks),b'a',b'b')
            self.assertIn(dest,range(len(labels)))
            self.assertEqual((labels[dest],got),(expected,log))
            self.assertEqual((client.stop,client.result&MASK),(mem[STOP],mem[RESULT]))


if __name__=='__main__':
    unittest.main()
