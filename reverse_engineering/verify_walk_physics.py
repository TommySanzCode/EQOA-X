"""Seal/verify the new walk milestones and prior snapshots without rebuilding or execution."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / 'WALK_PHYSICS_CHECKPOINT.json'
PREVIOUS_SHA = '9e31a6fdc29fe7f48fd8e692ca29cb26d7438d240f4987cda6a7913cbab7cd61'
EVIDENCE_SHA = '33f3f72fe45a08b96b456f89d92a58004a04e55777fd79e301fb93bd9afdb663'
PROJECTS = ('walk_physics', 'walk_xbox_link')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def row(path, base):
    return {'path': path.relative_to(base).as_posix(), 'bytes': path.stat().st_size, 'sha256': sha(path)}


def check(base, entry):
    p = base / entry['path']
    assert p.stat().st_size == entry['bytes'] and sha(p) == entry['sha256'], str(p)


def check_inner(path):
    data = json.loads(path.read_text(encoding='utf-8'))
    assert len(data['files']) == data['file_count']
    assert sum(r['bytes'] for r in data['files']) == data['total_bytes']
    for r in data['files']: check(path.parent, r)
    return data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seal', action='store_true')
    args = parser.parse_args()
    previous_path = ROOT / 'CONTINUATION_CHECKPOINT.json'
    assert sha(previous_path) == PREVIOUS_SHA
    previous = json.loads(previous_path.read_text(encoding='utf-8'))
    for r in previous['files']: check(ROOT, r)
    proc = subprocess.run([sys.executable, '-B', str(ROOT / 'verify_continuation.py')], capture_output=True,
        text=True, timeout=30, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    assert proc.returncode == 0, proc.stderr
    prior = json.loads(proc.stdout)
    assert prior['status'] == 'pass' and prior['manifest_sha256'] == PREVIOUS_SHA
    evidence_path = ROOT / 'native_prototype/runtime_evidence/2026-09-11_camera_hardware/checkpoint.json'
    assert sha(evidence_path) == EVIDENCE_SHA
    evidence = check_inner(evidence_path)
    if args.seal:
        assert not MANIFEST.exists(), 'Preserve the checkpoint; create a new milestone for later edits.'
        milestones = []
        for name in PROJECTS:
            folder = ROOT / 'native_prototype' / name
            checkpoint = folder / 'checkpoint.json'
            assert not checkpoint.exists(), str(checkpoint)
            files = [row(p, folder) for p in sorted(folder.rglob('*')) if p.is_file() and '__pycache__' not in p.parts]
            payload = {'scope': name + ' finite diagnostic with source, host and/or static target evidence',
                'file_count': len(files), 'total_bytes': sum(r['bytes'] for r in files), 'files': files,
                'original_execution': False, 'new_xbox_execution': False}
            checkpoint.write_text(json.dumps(payload, indent=2) + '\n', encoding='utf-8')
            check_inner(checkpoint)
            milestones.append({'name': name, 'manifest': row(checkpoint, ROOT)})
        payload = {'scope': 'Walking physics implementation, walking Xbox numerical diagnostic and prior preservation',
            'previous_manifest_sha256': PREVIOUS_SHA, 'camera_hardware_evidence_sha256': EVIDENCE_SHA,
            'milestones': milestones, 'files': [row(ROOT / name, ROOT) for name in
                ('WALK_PHYSICS_REPORT.md', 'verify_walk_physics.py', 'inspect_walk_continuation.py', 'prepare_walk_audit.py')],
            'original_iso_rehashed': False, 'original_execution': False, 'new_xbox_execution': False}
        MANIFEST.write_text(json.dumps(payload, indent=2) + '\n', encoding='utf-8')
    current = json.loads(MANIFEST.read_text(encoding='utf-8'))
    assert current['previous_manifest_sha256'] == PREVIOUS_SHA and current['camera_hardware_evidence_sha256'] == EVIDENCE_SHA
    count = byte_count = 0
    for milestone in current['milestones']:
        check(ROOT, milestone['manifest'])
        inner = check_inner(ROOT / milestone['manifest']['path'])
        count += inner['file_count'] + 1
        byte_count += inner['total_bytes'] + milestone['manifest']['bytes']
    for r in current['files']:
        check(ROOT, r)
        count += 1
        byte_count += r['bytes']
    print(json.dumps({'status': 'pass', 'new_files_checked': count, 'new_bytes_checked': byte_count,
        'preserved_continuation_files': prior['new_files_checked'], 'preserved_morning_files': prior['preserved_morning_files_checked'],
        'preserved_camera_evidence_files': evidence['file_count'], 'mismatches': 0,
        'manifest_sha256': sha(MANIFEST), 'rebuild_or_original_or_target_execution': False}))


if __name__ == '__main__':
    main()
