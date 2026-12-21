"""Original full-turn lookup behavior, negative angles and signed wrap edges."""
from pathlib import Path
import hashlib
import json
import random
import struct
import sys
import time

sys.dont_write_bytecode = True
from recover_table import CompleteInitializer, TABLE, COUNT, MASK, signed

HERE = Path(__file__).resolve().parent
table = (HERE / 'original_table.bin').read_bytes()
recovery = json.loads((HERE / 'recovery_verification.json').read_text())
assert hashlib.sha256(table).hexdigest() == recovery['table_sha256']
m = CompleteInitializer()
for i, word in enumerate(struct.unpack('<16385I', table)):
    m.store(TABLE + 4 * i, 4, word)
# Both functions only use their caller-owned 16-byte stack frame. Initialize
# that stack once; each call retains original loads/stores and saved ra, without
# repeatedly zeroing unrelated stack memory between independent calls.
m.zero(0x7c000, 0x4000)
rng = random.Random(0x14c6c4)
angles = list(range(65536)) + list(range(-65536, 0))
angles += [signed(base + delta, 32) for base in (0x7fffffff, 0x80000000, 0x7fffc000, 0xffffc000)
           for delta in range(-32, 33)]
angles += [signed(rng.getrandbits(32), 32) for _ in range(4096)]
actual = bytearray()
steps = 0
started = time.monotonic()
for i, angle in enumerate(angles):
    row = [angle & 0xffffffff]
    for entry in (0x14c6c4, 0x14c760):
        m.r[29], m.r[31], m.r[28], m.r[4], m.steps = 0x80000, 0xfffffffc, 0x50a7f0, angle & MASK, 0
        m.run(entry)
        row.append(m.f[0])
        steps += m.steps
    actual.extend(struct.pack('<III', *row))
    if (i + 1) % 32768 == 0:
        print(json.dumps(dict(cases=i+1, instructions=steps, seconds=round(time.monotonic()-started, 2))), flush=True)
assert table == b''.join(struct.pack('<I', m.load(TABLE+4*i, 4)) for i in range(COUNT))
(HERE / 'original_lookup.bin').write_bytes(actual)
report = dict(status='passed', cases=len(angles), original_calls=len(angles)*2,
              original_instructions=steps, unique_original_words=len(m.visited),
              output_bytes=len(actual), output_sha256=hashlib.sha256(actual).hexdigest(),
              table_sha256=recovery['table_sha256'],
              source_pins={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
                           (Path(__file__), HERE/'recover_table.py', HERE/'recovery_verification.json')},
              coverage='All 65,536 nonnegative turn angles and all 65,536 negative turn angles, 260 signed wrap boundary cases, 4,096 deterministic full-width values. Caller inputs are sign-extended 32-bit words.',
              scope='Original instructions executed on initialized recovered table, including cosine addiu wrap and signed-zero outputs. Not exhaustive over all 2^32 inputs; no original PS2 runtime capture.')
(HERE / 'lookup_recovery.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({k:v for k,v in report.items() if k != 'source_pins'}))
