"""Create the new Skitter COFF/XBE checker from the preserved walking checker."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
source = ROOT / 'native_prototype/walk_xbox_link/audit_target_link.py'
target = ROOT / 'native_prototype/skitter_xbox_link/audit_target_link.py'
text = source.read_text(encoding='utf-8')
changes = {
    'linked walking object': 'linked Skitter object',
    'be4aa6b51864e4d9f594db9bf27e78e4d490308443db47aa346fdd876314ba9c': 'a2ac87e4176eb078765197d5364148cd6130ad7edb607487f3e0d948a36be74c',
    '_eqoa_walk_': '_eqoa_skitter_',
    '_eqoa_run_walk_fixtures': '_eqoa_run_skitter_fixtures',
    "('pitch', 'directions', 'physics')": "('init', 'step', 'retry')",
    '4032': '5616',
    '1648': '3184',
    'WLK1-20260911-A': 'SKT1-20260911-A',
    "runtime_names = ('___fpclassifyf', '__fltused', '_cosf', '_fabsf', '_fmodf', '_memcpy', '_memset', '_powf', '_sinf', '_sqrtf', '_strcmp')":
        "runtime_names = ('___fpclassifyf', '__fltused', '_fabsf', '_memcpy', '_memset', '_sqrtf')",
    "== evidence['unique_dependency_count'] == 67": "== evidence['unique_dependency_count'] == 66",
}
for old, new in changes.items():
    assert old in text, old
    text = text.replace(old, new)
assert not target.exists()
target.write_text(text, encoding='utf-8')
print(target)
