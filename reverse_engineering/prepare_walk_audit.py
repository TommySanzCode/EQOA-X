"""Copy the preserved COFF/XBE checker into the new walk project and adapt its pins."""
from pathlib import Path

root = Path(__file__).resolve().parent
source = root / 'native_prototype/camera_xbox_link/audit_target_link.py'
target = root / 'native_prototype/walk_xbox_link/audit_target_link.py'
text = source.read_text(encoding='utf-8')
changes = {
    'linked camera object': 'linked walking object',
    '31b923224248b9cd1b8bdf4547bb6dbcc95dfa7fcbbe199061d9a481b9170c52': 'be4aa6b51864e4d9f594db9bf27e78e4d490308443db47aa346fdd876314ba9c',
    "build['headers']": "build['inputs']['inputs']",
    "_eqoa_camera_fixtures": "_eqoa_walk_fixtures",
    "_eqoa_camera_diagnostic": "_eqoa_walk_diagnostic",
    "_eqoa_run_camera_fixtures": "_eqoa_run_walk_fixtures",
    "('decision', 'physics', 'prepass', 'view')": "('pitch', 'directions', 'physics')",
    "'_eqoa_link_'": "'_eqoa_walk_link_'",
    '2688': '4032',
    '1104': '1648',
    "'_atan2f', ": '',
    "'_sinf')": "'_sinf', '_sqrtf')",
}
for old, new in changes.items():
    assert old in text, old
    text = text.replace(old, new)
text = text.replace("    fixture_bytes =", "    assert b'WLK1-20260911-A' in xbe\n    assert build['build_id'] == 'WLK1-20260911-A'\n    for path, pin in build['preserved_before_after'].items():\n        assert sha(Path(path)) == pin, path\n    fixture_bytes =")
assert not target.exists()
target.write_text(text, encoding='utf-8')
print(target)
