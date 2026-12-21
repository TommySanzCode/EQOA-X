"""Seal or verify this continuation and the preserved morning snapshot; no game execution."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / 'CONTINUATION_CHECKPOINT.json'
MILESTONES = ['walk_orientation', 'camera_xbox_link']
MORNING_SHA = 'e78197fbb4ce47d87f9ad60abd1120d0a9ccab74405081ebb1d4c128e897c8a7'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def entry(path):
    return {'path': path.relative_to(ROOT).as_posix(), 'bytes': path.stat().st_size, 'sha256': sha(path)}


def check(base, row):
    path = base / row['path']
    assert path.stat().st_size == row['bytes'] and sha(path) == row['sha256'], path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seal', action='store_true')
    args = parser.parse_args()
    morning_path = ROOT / 'MORNING_CHECKPOINT.json'
    assert sha(morning_path) == MORNING_SHA
    old = json.loads(morning_path.read_text(encoding='utf-8'))
    checker_pin = next(row for row in old['files'] if row['path'] == 'verify_morning.py')
    check(ROOT, checker_pin)
    p = subprocess.run([sys.executable, '-B', str(ROOT / 'verify_morning.py')],
                       capture_output=True, text=True, timeout=30,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    assert p.returncode == 0, p.stderr
    preserved = json.loads(p.stdout)
    assert preserved['status'] == 'pass' and preserved['mismatches'] == 0
    if args.seal:
        assert not MANIFEST.exists(), 'Preserve this checkpoint; use a new one for later changes.'
        records = []
        for name in MILESTONES:
            path = ROOT / 'native_prototype' / name / 'checkpoint.json'
            m = json.loads(path.read_text(encoding='utf-8'))
            assert len(m['files']) == m['file_count'] and sum(r['bytes'] for r in m['files']) == m['total_bytes']
            for row in m['files']:
                check(path.parent, row)
            records.append({'name': name, 'manifest': entry(path)})
        payload = {'scope': 'Two new diagnostic milestones and continuation report; preserved morning snapshot',
                   'morning_manifest_sha256': MORNING_SHA, 'milestones': records,
                   'files': [entry(ROOT / name) for name in ('CONTINUATION_REPORT.md', 'verify_continuation.py')],
                   'original_iso_rehashed': False, 'game_or_target_execution': False}
        MANIFEST.write_text(json.dumps(payload, indent=2) + '\n', encoding='utf-8')
    current = json.loads(MANIFEST.read_text(encoding='utf-8'))
    assert current['morning_manifest_sha256'] == MORNING_SHA
    total, byte_count = 0, 0
    for milestone in current['milestones']:
        row = milestone['manifest']
        check(ROOT, row)
        total += 1
        byte_count += row['bytes']
        path = ROOT / row['path']
        inner = json.loads(path.read_text(encoding='utf-8'))
        for row in inner['files']:
            check(path.parent, row)
            total += 1
            byte_count += row['bytes']
    for row in current['files']:
        check(ROOT, row)
        total += 1
        byte_count += row['bytes']
    print(json.dumps({'status': 'pass', 'new_files_checked': total, 'new_bytes_checked': byte_count,
                      'preserved_morning_files_checked': preserved['files_checked'], 'mismatches': 0,
                      'manifest_sha256': sha(MANIFEST), 'original_iso_rehashed': False,
                      'rebuild_or_game_execution': False}))


if __name__ == '__main__':
    main()
