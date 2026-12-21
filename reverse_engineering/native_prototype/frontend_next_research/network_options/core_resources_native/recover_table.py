"""Execute the complete original Core resource initializer, without host sin()."""
from pathlib import Path
import hashlib
import importlib.util
import json
import struct
import sys
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
SOURCE = PARENT / 'rounded_pointer_contract'
sys.path.insert(0, str(SOURCE))
spec = importlib.util.spec_from_file_location('core_original_rounded', SOURCE / 'original_runner.py')
original = importlib.util.module_from_spec(spec)
spec.loader.exec_module(original)
from source_tools import listing

TABLE = 0x010cd6d0
COUNT = 16385
GUARD = 0x00502eac
LIMIT = 200_000_000
MASK = (1 << 64) - 1


def signed(value, width):
    value &= (1 << width) - 1
    return value - (1 << width) if value & (1 << (width - 1)) else value


class CompleteInitializer(original.Machine):
    def __init__(self):
        super().__init__()
        self.armed = False
        self.table_writes = 0
        self.guard_writes = []
        self.started = time.monotonic()

    def store(self, address, size, value):
        if self.armed and TABLE <= address < TABLE + COUNT * 4:
            assert size == 4 and address == TABLE + self.table_writes * 4
            assert self.load(GUARD, 4) == 0, 'Guard set before table completion'
            self.table_writes += 1
            if self.table_writes % 1024 == 0:
                print(json.dumps(dict(entries=self.table_writes, instructions=self.steps,
                                      elapsed_seconds=round(time.monotonic() - self.started, 2))), flush=True)
        if self.armed and address == GUARD:
            assert size == 4 and value == 1 and self.table_writes == COUNT
            self.guard_writes.append(dict(after_entries=self.table_writes, value=value))
        super().store(address, size, value)

    def run(self, pc):
        # Same branch/delay-slot dispatch as the retained focus interpreter.
        # Only its 100,000-instruction budget is enlarged for the complete loop.
        while pc != 0xfffffffc:
            if self.steps >= LIMIT:
                raise AssertionError(('Instruction bound', hex(pc)))
            if pc not in self.words:
                raise AssertionError(('Unexported instruction', hex(pc)))
            self.visited.add(pc)
            if pc == 0x19ba68:
                self.ratios.append(self.f[12])
            self.pc = pc
            w = self.words[pc]
            op, rs, rt, fn = w >> 26, w >> 21 & 31, w >> 16 & 31, w & 63
            if op in (4, 5, 6, 7, 0x14, 0x15, 0x16, 0x17, 1) or (op == 0x11 and rs == 8):
                self.steps += 1
                likely = op in (0x14, 0x15, 0x16, 0x17)
                if op == 0x11:
                    assert rt in (0, 1, 2, 3)
                    take = self.condition == bool(rt & 1)
                    likely = bool(rt & 2)
                elif op in (4, 0x14):
                    take = self.r[rs] == self.r[rt]
                elif op in (5, 0x15):
                    take = self.r[rs] != self.r[rt]
                elif op in (6, 0x16):
                    take = signed(self.r[rs], 64) <= 0
                elif op in (7, 0x17):
                    take = signed(self.r[rs], 64) > 0
                else:
                    assert rt in (0, 1, 2, 3)
                    take = (signed(self.r[rs], 64) < 0) == (rt % 2 == 0)
                    likely = rt >= 2
                if take or not likely:
                    self.visited.add(pc + 4)
                    self.plain(self.words[pc + 4])
                pc = pc + 4 + signed(w & 65535, 16) * 4 if take else pc + 8
            elif op in (2, 3) or (op == 0 and fn in (8, 9)):
                self.steps += 1
                target = (((pc + 4) & 0xf0000000) | ((w & 0x3ffffff) << 2)) if op in (2, 3) else self.r[rs] & 0xffffffff
                link = op == 3 or (op == 0 and fn == 9)
                if link:
                    self.r[31 if op == 3 else w >> 11 & 31] = pc + 8
                self.visited.add(pc + 4)
                self.plain(self.words[pc + 4])
                if target in self.words or target == 0xfffffffc:
                    pc = target
                else:
                    self.api(target)
                    pc = pc + 8 if link else self.r[31] & 0xffffffff
            else:
                self.plain(w)
                pc += 4


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    raw, words, pins, _ = listing()
    assert sha(raw) == 'c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'
    m = CompleteInitializer()
    assert m.load(0x1c28b0 + 0x48, 4) == 0x14d314
    assert struct.unpack('<d', struct.pack('<Q', m.load(0x4fccc8, 8)))[0] == 1.5707963267948966
    assert struct.unpack('<d', struct.pack('<Q', m.load(0x4fccd0, 8)))[0] == 16385.0
    m.store(GUARD, 4, 0)
    m.armed = True
    _, count = m.invoke(0x14d314)
    m.armed = False
    assert m.table_writes == COUNT and m.guard_writes == [dict(after_entries=COUNT, value=1)]
    assert m.load(GUARD, 4) == 1 and m.r[17] == 0  # s1 restored by the actual epilogue
    values = [m.load(TABLE + i * 4, 4) for i in range(COUNT)]
    assert values[0] == 0 and values[-1] == 0x3f7fffff
    assert all(a <= b for a, b in zip(values, values[1:]))
    visited = sorted(m.visited)
    skips = []
    for guard in (1, 9, 0x80000000, 0xffffffff):
        m.store(GUARD, 4, guard)
        _, steps = m.invoke(0x14d314)
        assert m.load(GUARD, 4) == guard
        assert values == [m.load(TABLE + i * 4, 4) for i in range(COUNT)]
        skips.append(dict(guard=f'{guard:08x}', instructions=steps))
    # The complete output is retained independently of the native header generator.
    payload = struct.pack('<' + 'I' * COUNT, *values)
    (HERE / 'original_table.bin').write_bytes(payload)
    used = {f'{address:08x}': f'{words[address]:08x}' for address in visited}
    (HERE / 'executed_words.json').write_text(json.dumps(used, indent=2) + '\n')
    inputs = {}
    for module in list(sys.modules.values()):
        file = getattr(module, '__file__', None)
        if file:
            path = Path(file).resolve()
            if path.is_relative_to(PARENT) and path.is_file():
                inputs[path.relative_to(PARENT).as_posix()] = sha(path.read_bytes())
    for rel, digest in pins.items():
        path = SOURCE / rel
        if not path.exists():
            path = PARENT / rel
        assert sha(path.read_bytes()) == digest
        inputs[path.relative_to(PARENT).as_posix()] = digest
    # importlib-created modules are not all registered in sys.modules.
    for folder in ('rounded_pointer_contract', 'pane_geometry_contract', 'initial_composition_contract',
                   'focus_navigation_contract', 'initial_input_contract'):
        for path in (PARENT / folder).glob('*.py'):
            inputs[path.relative_to(PARENT).as_posix()] = sha(path.read_bytes())
    inputs['core_resources_native/recover_table.py'] = sha(Path(__file__).read_bytes())
    report = dict(status='passed', original_elf_sha256=sha(raw), entry='0014d314', initializer='0014eda8',
                  table=f'{TABLE:08x}', guard=f'{GUARD:08x}', entries=COUNT, bytes=len(payload),
                  original_instructions=count, unique_original_words=len(visited),
                  sequential_table_writes=m.table_writes, guard_writes=m.guard_writes,
                  table_sha256=sha(payload), first=f'{values[0]:08x}', last=f'{values[-1]:08x}',
                  nonzero_guard_runs=skips, elapsed_seconds=round(time.monotonic() - m.started, 2),
                  inputs=inputs,
                  scope='Complete original constructor and 16,385-iteration software-double initializer executed by retained bounded MIPS interpreter. No host sine substitution. Native resource initialization timing and original PS2 runtime parity are unverified.')
    (HERE / 'recovery_verification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('status', 'entries', 'original_instructions', 'table_sha256', 'elapsed_seconds')}), flush=True)


if __name__ == '__main__':
    main()
