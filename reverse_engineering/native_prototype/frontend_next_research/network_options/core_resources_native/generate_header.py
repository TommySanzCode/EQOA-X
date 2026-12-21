"""Deterministically format the original-instruction result for native inclusion."""
from pathlib import Path
import hashlib
import json
import struct

HERE = Path(__file__).resolve().parent
report = json.loads((HERE / 'recovery_verification.json').read_text())
payload = (HERE / 'original_table.bin').read_bytes()
assert report['status'] == 'passed' and report['entries'] == 16385
assert len(payload) == 16385 * 4
assert hashlib.sha256(payload).hexdigest() == report['table_sha256']
values = struct.unpack('<16385I', payload)
text = '// Derived from the complete original Core initializer; see recovery_verification.json.\n'
text += '// Original table SHA-256: ' + report['table_sha256'] + '\n'
for i in range(0, len(values), 8):
    text += '    ' + ', '.join(f'0x{v:08x}u' for v in values[i:i + 8]) + ',\n'
target = HERE / 'original_table.inc'
target.write_bytes(text.encode('ascii'))
print(json.dumps(dict(status='generated', words=len(values), bytes=target.stat().st_size,
                     sha256=hashlib.sha256(target.read_bytes()).hexdigest())))
