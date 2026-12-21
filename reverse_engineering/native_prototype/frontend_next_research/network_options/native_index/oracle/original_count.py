"""Execute four pinned NETCNF IOP routines; file/strtol services are fixtures.

This is a bounded instruction oracle, not PS2 execution or an IOP emulator.
Only the count-only call (third argument zero) and the documented fixture
domain are supported. Unsupported operations fail rather than being guessed.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
SCAN = HERE.parents[1] / 'play_scan'
ROOT = HERE.parents[4]
MODULE_SHA = '77b1bc3ee298cac40f7db973b19b1e5a995a28bddda0927510152dfbd80e3fc5'
FUNCTIONS = {0x2344: 388, 0x2110: 96, 0x1b64: 232, 0x1b18: 76}
MASK = 0xffffffff
BOUNDARIES = {'MissingBuffer': 1, 'MissingTerminator': 2, 'FieldLimit': 3,
              'NumericRange': 4, 'CountRange': 5}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def signed(value, bits=32):
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >> (bits - 1) else value


class Boundary(Exception):
    def __init__(self, kind):
        self.kind = kind
        super().__init__(kind)


def sections(raw):
    if raw[:7] != b'\x7fELF\x01\x01\x01':
        raise ValueError('Expected ELF32 little endian')
    if struct.unpack_from('<HH', raw, 16) != (0xff80, 8):
        raise ValueError('Expected original IOP MIPS module')
    offset = struct.unpack_from('<I', raw, 32)[0]
    size, count, names = struct.unpack_from('<HHH', raw, 46)
    if size != 40:
        raise ValueError('Unexpected section header size')
    rows = [struct.unpack_from('<10I', raw, offset + i * size) for i in range(count)]
    strings = raw[rows[names][4]:rows[names][4] + rows[names][5]]
    return {strings[r[0]:].split(b'\0', 1)[0].decode(): r for r in rows}


def source(base=0):
    """Validate original bytes/listings and apply the recorded relocations.

    All selected relocation records have symbol zero. IRX relocation uses the
    module load delta; source addends are already module-relative. HI16/LO16
    pairs and J/JAL words are relocated, with zero-base identity checked.
    """
    if base not in (0, 0x100000, 0x108000):
        raise ValueError('Only reviewed isolated fixture load bases are supported')
    raw = (ROOT / 'extracted/MODULES/NETCNF.IRX').read_bytes()
    if sha(raw) != MODULE_SHA:
        raise ValueError('Original NETCNF module hash changed')
    sec = sections(raw)
    text = sec['.text']
    if text[3:6] != (0, 0xa0, 0x92d0):
        raise ValueError('Original .text mapping changed')
    ev_raw = (SCAN / 'source_evidence.json').read_bytes()
    ev = json.loads(ev_raw)
    originals = {}
    pins = {'module': MODULE_SHA, 'source_evidence': sha(ev_raw)}
    for address, length in FUNCTIONS.items():
        path = SCAN / 'source' / f'netcnf_{address:08x}.bin'
        data = path.read_bytes()
        row = next(r for r in ev['functions'] if r['module'] == 'NETCNF' and r['address'] == address)
        if len(data) != length or sha(data) != row['original_sha256'] or data != raw[0xa0 + address:0xa0 + address + length]:
            raise ValueError(f'Original function bytes changed: {address:x}')
        pins[path.name] = sha(data)
        originals.update(zip(range(address, address + length, 4), struct.unpack(f'<{length // 4}I', data)))
    listed = set()
    for directory in sorted(SCAN.glob('netcnf_export_*')):
        if not directory.is_dir():
            continue
        path = directory / 'instructions.tsv'
        rel = str(path.relative_to(ROOT))
        if sha(path.read_bytes()) != ev['inputs'][rel]:
            raise ValueError('Pinned Ghidra listing changed')
        for row in csv.DictReader(path.open(), delimiter='\t'):
            address = int(row['address'], 16)
            if address in originals:
                if int.from_bytes(bytes.fromhex(row['bytes']), 'little') != originals[address]:
                    raise ValueError('Listing disagrees with original word')
                listed.add(address)
    if listed != set(originals):
        raise ValueError('Incomplete instruction listing')
    rel = sec['.rel.text']
    if rel[1] != 9 or rel[9] != 8:
        raise ValueError('Unexpected text relocation section')
    records = []
    for off in range(rel[4], rel[4] + rel[5], 8):
        address, info = struct.unpack_from('<II', raw, off)
        if address in originals:
            if info >> 8 != 0 or info & 255 not in (4, 5, 6):
                raise ValueError('Unsupported selected IRX relocation')
            records.append((address, info & 255))
    words = dict(originals)
    pending = []
    for address, typ in records:
        word = originals[address]
        if typ == 4:
            target = ((word & 0x3ffffff) << 2) + base
            words[address] = (word & 0xfc000000) | ((target >> 2) & 0x3ffffff)
        elif typ == 5:
            pending.append(address)
        else:
            if not pending:
                raise ValueError('Unpaired LO16 relocation in selected routines')
            for high in pending:
                full = ((originals[high] & 65535) << 16) + signed(word, 16) + base
                words[high] = (originals[high] & 0xffff0000) | (((full + 0x8000) >> 16) & 65535)
            words[address] = (word & 0xffff0000) | ((word + base) & 65535)
            pending.clear()
    if pending or (base == 0 and words != originals):
        raise ValueError('Incomplete/nonidentity zero-base relocation')
    return {a + base: w for a, w in words.items()}, {
        'inputs': pins, 'module_base': base, 'word_count': len(words),
        'relocations': [{'offset': a, 'type': t, 'symbol': 0,
                         'original_word': originals[a], 'relocated_word': words[a]}
                        for a, t in records],
        'relocation_section_sha256': sha(raw[rel[4]:rel[4] + rel[5]])}


def decimal_fixture(raw):
    """Representable signed32 decimal prefix only; no host C-library overflow."""
    match = re.match(rb'[ \t\n\v\f\r]*([+-]?)([0-9]*)', raw)
    digits = match[2]
    # A digit-count check avoids Python's configurable huge-int parser limit.
    significant = digits.lstrip(b'0')
    if len(significant) > 10:
        raise Boundary('NumericRange')
    value = int(significant or b'0') * (-1 if match[1] == b'-' else 1)
    if not -(1 << 31) <= value < (1 << 31):
        raise Boundary('NumericRange')
    return value


class Machine:
    BUFFER = 0x500000
    STACK = 0x600000
    RETURN = 0xffff0000

    def __init__(self, raw, requested, base=0, alignment=0, normalize=0, load=1, program=None):
        if not raw:
            raise Boundary('MissingBuffer')
        if b'\0' not in raw:
            raise Boundary('MissingTerminator')
        if len(raw) > 1048576 or alignment not in (0, 1, 2, 3):
            raise ValueError('Owned fixture exceeds bounded domain')
        if not -(1 << 31) <= requested < (1 << 31):
            raise ValueError('Requested type must be signed32')
        self.words, self.provenance = program or source(base)
        self.base = base
        self.raw = raw
        self.buf = self.BUFFER + alignment
        self.normalize = normalize
        self.load = load
        self.r = [0] * 32
        self.pending = None
        self.mem = {}
        self.ranges = [(self.buf, self.buf + len(raw), False),
                       (self.STACK - 0x1000, self.STACK, True),
                       (base + 0xa560, base + 0xc880, True),
                       (0x400000, 0x400040, False)]
        for i, byte in enumerate(raw):
            self.mem[self.buf + i] = byte
        for i, byte in enumerate(b'owned-index-fixture\0'):
            self.mem[0x400000 + i] = byte
        self.r[4:7] = [0x400000, requested & MASK, 0]
        self.r[29], self.r[31] = self.STACK, self.RETURN
        self.saved = {i: 0x12340000 + i for i in list(range(16, 24)) + [30]}
        self.r[:] = [self.saved.get(i, x) for i, x in enumerate(self.r)]
        self.steps = 0
        self.visited = set()
        self.calls = []
        self.fields = []
        self.current_line = 0
        self.scratch_write = False
        self.free_seen = False

    def read(self, address, size):
        if not any(lo <= address and address + size <= hi for lo, hi, _ in self.ranges):
            raise ValueError(f'Unowned memory read: {address:x}/{size}')
        return sum(self.mem.get(address + i, 0) << (i * 8) for i in range(size))

    def write(self, address, value, size):
        if not any(lo <= address and address + size <= hi and writable for lo, hi, writable in self.ranges):
            raise ValueError(f'Unowned/read-only memory write: {address:x}/{size}')
        if self.scratch_write and address >= self.base + 0xb160:
            raise Boundary('FieldLimit')
        for i in range(size):
            self.mem[address + i] = (value >> (8 * i)) & 255

    def cstring(self, address):
        data = bytearray()
        while self.read(address, 1):
            data.append(self.read(address, 1))
            address += 1
        return bytes(data)

    def external(self, address):
        a = address - self.base
        self.calls.append(a)
        if self.pending:
            raise ValueError('Unexpected load delay crossing a fixture boundary')
        if a == 0x91bc:
            if self.r[4:6] != [self.base + 0xbc60, 0x400000]:
                raise ValueError('Unexpected path-copy fixture arguments')
            for i, byte in enumerate(self.cstring(self.r[5]) + b'\0'):
                self.write(self.r[4] + i, byte, 1)
            self.r[2] = self.r[4]
        elif a == 0x19ac:
            if self.r[4] != self.base + 0xbc60:
                raise ValueError('Unexpected path-normalization fixture argument')
            self.r[2] = self.normalize & MASK
        elif a == 0x2170:
            if self.r[4:6] != [self.base + 0xbc60, self.base + 0xa580]:
                raise ValueError('Unexpected file-loading fixture arguments')
            if self.load > 0:
                self.write(self.r[5], self.buf, 4)
            self.r[2] = self.load & MASK
        elif a == 0x91d4:
            if self.r[4:7] != [self.base + 0xb060, 0, 10]:
                raise ValueError('Unexpected strtol fixture arguments')
            field = self.cstring(self.r[4])
            value = decimal_fixture(field)
            self.fields.append({'line_offset': self.current_line, 'field_hex': field.hex(), 'decimal': value})
            self.r[2] = value & MASK
        elif a == 0x911c:
            if self.r[4] != self.base + 0xac70:
                raise ValueError('Unexpected cleanup enter fixture')
            self.write(self.r[4], 0x87654321, 4)
            self.r[2] = 0
        elif a == 0x90cc:
            if self.r[4] != self.buf or self.free_seen:
                raise ValueError('Unexpected/double cleanup free fixture')
            self.free_seen = True
            self.r[2] = 0
        elif a == 0x9124:
            if self.r[4] != 0x87654321 or not self.free_seen:
                raise ValueError('Unexpected cleanup exit fixture')
            self.r[2] = 0
        else:
            raise ValueError(f'Unsupported external call: {a:x}')
        self.r[0] = 0

    def instruction(self, pc, delay=False):
        if pc not in self.words:
            raise ValueError(f'Unowned instruction: {pc:x}')
        self.steps += 1
        if self.steps > 20000000:
            raise ValueError('Instruction deadline exceeded')
        self.visited.add(pc - self.base)
        if pc - self.base == 0x2110:
            self.current_line = self.r[5] - self.buf
        if pc - self.base == 0x1b64:
            if self.r[6] != 0 or self.r[4] != self.base + 0xb060:
                raise ValueError('Record output/field>0 path is outside count-only scope')
            self.scratch_write = True
        w = self.words[pc]
        op, rs, rt, rd, sa, fn = w >> 26, (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31, (w >> 6) & 31, w & 63
        imm = signed(w, 16)
        r = self.r[:]
        addr = (r[rs] + imm) & MASK
        write = None
        pending = None
        branch = None
        external = False
        if op == 9:
            write = (rt, r[rs] + imm)
        elif op == 15:
            write = (rt, (w & 65535) << 16)
        elif op in (32, 35, 36):
            value = self.read(addr, 4 if op == 35 else 1)
            pending = (rt, signed(value, 8) if op == 32 else value)
        elif op in (40, 43):
            self.write(addr, r[rt], 4 if op == 43 else 1)
        elif op == 14:
            write = (rt, r[rs] ^ (w & 65535))
        elif op == 11:
            write = (rt, int(r[rs] < (imm & MASK)))
        elif op == 0:
            if fn == 0:
                write = (rd, r[rt] << sa)
            elif fn == 3:
                write = (rd, signed(r[rt]) >> sa)
            elif fn == 33:
                write = (rd, r[rs] + r[rt])
            elif fn == 38:
                write = (rd, r[rs] ^ r[rt])
            elif fn == 8:
                branch = r[rs]
                if pc - self.base == 0x1c44:
                    self.scratch_write = False
            else:
                raise ValueError(f'Unsupported SPECIAL instruction {pc:x}: {w:x}')
        elif op in (1, 4, 5, 6, 7):
            if op == 1 and rt != 0:
                raise ValueError('Unsupported REGIMM')
            take = {1: signed(r[rs]) < 0, 4: r[rs] == r[rt], 5: r[rs] != r[rt],
                    6: signed(r[rs]) <= 0, 7: signed(r[rs]) > 0}[op]
            branch = pc + 4 + imm * 4 if take else pc + 8
        elif op in (2, 3):
            branch = ((pc + 4) & 0xf0000000) | ((w & 0x3ffffff) << 2)
            if op == 3:
                write = (31, pc + 8)
                external = branch not in self.words
        else:
            raise ValueError(f'Unsupported instruction {pc:x}: {w:x}')
        if self.pending:
            self.r[self.pending[0]] = self.pending[1] & MASK
        if write:
            self.r[write[0]] = write[1] & MASK
        self.pending = pending
        self.r[0] = 0
        if branch is not None:
            if delay:
                raise ValueError('Control flow in delay slot is outside oracle scope')
            self.instruction(pc + 4, True)
            if external:
                self.external(branch)
                return pc + 8
            return branch
        return pc + 4

    def run(self):
        pc = self.base + 0x2344
        while pc != self.RETURN:
            pc = self.instruction(pc)
        if self.r[29] != self.STACK or any(self.r[i] != v for i, v in self.saved.items()) or self.pending:
            raise ValueError('Original ABI preservation failed')
        if self.normalize >= 0 and self.load > 0:
            if self.calls[-3:] != [0x911c, 0x90cc, 0x9124]:
                raise ValueError('Original successful count omitted cleanup')
        return signed(self.r[2])


def execute(raw, requested, base=0, alignment=0, normalize=0, load=1, program=None):
    machine = None
    try:
        machine = Machine(raw, requested, base, alignment, normalize, load, program)
        result = machine.run()
        status = 'original_count' if normalize >= 0 and load > 0 else 'fixture_service_result'
        return {'status': status, 'count': result if status == 'original_count' else None,
                'return_value': result, 'steps': machine.steps, 'fields': machine.fields,
                'calls': machine.calls, 'visited': sorted(machine.visited), 'module_base': base,
                'raw_sha256': sha(raw), 'original_hardware': False, 'original_external_services': False}
    except Boundary as error:
        # s3 is the original partial counter only after positive load; the line
        # offset was observed at the actual 0x2110 entry, not reparsed here.
        partial = signed(machine.r[19]) if machine else 0
        offset = machine.current_line if machine else len(raw) if error.kind == 'MissingTerminator' else 0
        return {'status': 'boundary', 'boundary': error.kind, 'native_boundary': BOUNDARIES[error.kind],
                'partial_count': partial, 'offset': offset, 'steps': machine.steps if machine else 0,
                'raw_sha256': sha(raw), 'original_hardware': False, 'original_external_services': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hex', help='Raw owned bytes, including terminating 00')
    parser.add_argument('--type', type=int, help='Requested signed32 record type')
    parser.add_argument('--base', type=lambda s: int(s, 0), default=0)
    parser.add_argument('--jsonl', action='store_true', help='Read {hex,type} objects from stdin')
    args = parser.parse_args()
    program = source(args.base)
    inputs = (json.loads(line) for line in sys.stdin if line.strip()) if args.jsonl else [{'hex': args.hex, 'type': args.type}]
    for item in inputs:
        if not isinstance(item.get('hex'), str) or type(item.get('type')) is not int:
            raise ValueError('Each input requires hex string and integer type')
        report = execute(bytes.fromhex(item['hex']), item['type'], args.base, program=program)
        report['provenance'] = program[1]
        print(json.dumps(report))


if __name__ == '__main__':
    main()
