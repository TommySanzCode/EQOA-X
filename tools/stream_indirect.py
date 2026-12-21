"""Shared row codec reachability from two synthetic, offline CLIENT dispatch paths."""
from collections import defaultdict
import struct

from tools.character_stream import Reader
from tools.frame_ee import STACK, signed
from tools.inventory_evidence import ROOTS
from tools.map_systems import CLIENT as BASE, SUPPORT, Evidence, check, hx
from tools.world_index import CLIENT, machine

BANK = CLIENT + 0x47388
LIST = BANK + 0x7788
DATA = 0x90000
ROW = 0x4f1ec8
ROUTINES = (0x41bcb0, 0x503dc0, 0x505ed0, 0x405300, 0x407f50, 0x408390, 0x407fe0,
            0x408728, 0x408428, 0x408650, 0x408528, 0x408490, 0x4070e0,
            0x405410, 0x4057b8, 0x405800, 0x4058b0, 0x407068, 0x407078, 0x4070a8,
            0x408e70, 0x408f98, ROW, 0x4f1d88)


def audit(e):
    """Index direct CLIENT callers of the full records, their arrays and row functions."""
    incoming = defaultdict(list)
    for pc, patch in e.reloc.items():
        if BASE <= pc < SUPPORT and patch['type'] == 4:
            incoming[(e.read(pc) & 0x3ffffff) << 2].append(pc)
    arrays = e.callees(ROOTS[1])[1:] + e.callees(ROOTS[2])[1:]
    check(len(arrays) == 32, 'full stream arrays')
    check(all(not incoming[a] and not e.refs[a] for a in ROOTS), 'new root reference')
    for i, a in enumerate(arrays):
        check(len(incoming[a]) == 1 and incoming[a][0] in e.body(ROOTS[1+i//16])
              and not e.refs[a], 'array reference')
    readers = {e.callees(x)[-1]:x for x in arrays[16:]}
    check(readers[ROW] == 0x501040, 'bid parser')
    for wrapper in (0x4f1c78, 0x4f1f78):
        check(not incoming[wrapper] and not e.refs[wrapper], 'extended row reference')
    check(e.strings[0x524da0].endswith('/VIBankControl.cpp'), 'bank file')
    return {hx(row): [hx(pc) for pc in sorted(incoming[row]) if pc not in e.body(wrapper)]
            for row, wrapper in readers.items() if len(incoming[row]) > 1}


def bid(reader):
    """The three padding bytes in a 24-byte record are not serialized."""
    return tuple(reader.signed() for _ in range(5)) + (reader.take(1)[0],)


def apply(rows, data):
    """Host reconstruction for the three known bank subcases, already inside 1206."""
    reader = Reader(data)
    case = reader.take(1)[0]
    result = list(rows)
    if case == 0x84:
        result.append(bid(reader))
    elif case in (0x85, 0x86):
        row = bid(reader) if case == 0x86 else None
        key = row[1] if row else reader.signed()
        for i, old in enumerate(result):
            if old[1] == key:
                if row:
                    result[i] = row
                else:
                    del result[i]
                break
    else:
        raise ValueError('outside verified bank cases')
    check(reader.pos == len(data), 'trailing bytes')
    return result


class BankTrace:
    """Execute linked reader, jump table, list operations and world bank initialization."""
    def __init__(self, e):
        m = self.m = machine(e)
        m.words.update({pc:e.read(pc) for a in ROUTINES for pc in e.body(a)})
        for pc in (0x4058a8, 0x405974):
            check(e.read(pc-4)==0x03e00008 and e.read(pc)==0x27bd0060, 'bank epilogue')
            m.words[pc] = e.read(pc)
        self.heap = 0x100000
        self.live = set()
        self.sounds = []
        self.sites = []
        self.rows = []
        self.dispatch = []
        self.table = tuple(e.pointer(0x524de0+i*4) for i in range(10))

        def allocate(r):
            check(0 < r[4] <= 32*64 and self.heap < 0x200000, 'fixture heap bound')
            r[2] = self.heap
            self.live.add(r[2])
            self.heap += r[4]

        def release(r):
            self.live.remove(r[4])

        def copy(r):
            dst, src, n = r[4:7]
            check(DATA <= src <= src+n <= self.end, 'fixture source')
            if n:
                m.store(dst, m.read(src,n), n)
            r[2] = dst

        m.hooks = {0x515f08:allocate, 0x515e90:release, 0x1309bc:copy,
                   0x8c42f0:lambda r:self.sounds.append(tuple(r[4:6])),
                   0x42d288:lambda r:None, 0x42d390:lambda r:check(r[5]==0, 'empty array'),
                   0x426f78:lambda r:None}
        m.watch[ROW] = lambda r:self.sites.append(r[31]-8)
        m.watch[0x405460] = lambda r:self.dispatch.append(r[4])
        m.store(BANK, CLIENT)
        for i in (12,16,20):
            m.store(LIST+i,-1)

    def verify(self):
        m = self.m
        count, cap, base, free, first, last = struct.unpack_from('<6i', m.mem, LIST)
        check(count == len(self.rows) and cap <= 64, 'descriptor size')
        check(self.live == ({base} if base else set()), 'allocation lifetime')
        index, prev, used = first, -1, set()
        for expected in self.rows:
            check(0 <= index < cap and index not in used, 'occupied slot')
            p = base + 32*index
            check(struct.unpack_from('<5iB',m.mem,p) == expected, 'decoded record')
            check(signed(m.read(p+28)) == prev, 'previous link')
            used.add(index)
            prev, index = index, signed(m.read(p+24))
        check(index == -1 and prev == last, 'tail')
        while free != -1:
            check(0 <= free < cap and free not in used, 'free slot')
            used.add(free)
            p = base + 32*free
            check(signed(m.read(p+28)) == -2, 'free marker')
            free = signed(m.read(p+24))
        check(len(used) == cap, 'lost slot')

    def run(self, data, world):
        m = self.m
        self.end = DATA+len(data)
        m.mem[DATA:self.end] = data
        m.store(CLIENT+0x7560, 0x80000)
        stream = STACK-0x80-0x960
        pending = iter((0x80200, 0))
        released = []

        def reply(x):
            return lambda r:r.__setitem__(2,x)

        m.hooks.update({0x8d45d8:lambda r:r.__setitem__(2,next(pending)),
                        0x8d74d8:reply(0), 0x8d7430:reply(0xfb),
                        0x8d7438:reply(DATA), 0x8d7440:reply(len(data)),
                        0x8d7410:lambda r:released.append(r[31]-8)})
        if world:
            m.run(0x420290,CLIENT,stop=0x41bf10,final_sp=stream-0xe0)
        else:
            m.run(0x420290,CLIENT)
            check(released == [0x42047c], 'event release')
        check(m.read(stream+0x10) == len(data) and not m.read(stream+0x14), 'cursor')
        self.verify()

    def world(self, data):
        """Input is the signed count followed by encoded bid records."""
        reader = Reader(data)
        n = reader.signed()
        check(0 <= n <= 64, 'fixture row count')
        self.rows = [bid(reader) for _ in range(n)]
        check(reader.pos == len(data), 'fixture extent')
        self.sites.clear()
        # Empty text, zero detail, empty counts, zero fixed fields. No bank items.
        self.run(b'\x0d\x00'+bytes(63)+bytes(6)+data+b'\x01', True)
        check(self.sites == [0x40877c]*n and self.m.read(BANK+0x78cc)==1, 'world path')

    def update(self, data):
        self.rows = apply(self.rows, data)
        self.sites.clear()
        self.sounds.clear()
        self.dispatch.clear()
        self.m.store(BANK+0x78c8, 1)
        self.run(b'\x06\x12'+data, False)
        case = data[0]
        check(self.dispatch == [self.table[case-0x80]], 'indirect destination')
        expected = {0x84:[0x4057cc], 0x85:[], 0x86:[0x4058d0]}
        check(self.sites == expected[case], 'row reader callsite')
        check(self.sounds == [(CLIENT+4,5)], 'sound dispatch')
        check(self.m.read(BANK+0x78c8) == int(case != 0x84), 'add completion')


if __name__ == '__main__':
    print(audit(Evidence()))
