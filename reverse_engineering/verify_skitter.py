"""Seal/verify the Skitter milestones and all earlier checkpoints without rebuilding."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / 'SKITTER_CHECKPOINT.json'
PREVIOUS_SHA = '5503ce18793a60d04e07f5f187aed59ae596ff25a195895412778854aa84bf66'
EVIDENCE_SHA = '3fe0c2d31bc00f8cdafbae6de383c68daf754ea6ec261d0ec5c44eed7d58e51d'
PROJECTS = ('collision_skitter', 'skitter_xbox_link')


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def entry(path, base):
    return {'path': path.relative_to(base).as_posix(), 'bytes': path.stat().st_size, 'sha256': sha(path)}


def check(base, row):
    p = base / row['path']
    assert p.stat().st_size == row['bytes'] and sha(p) == row['sha256'], str(p)


def check_inner(path):
    data = json.loads(path.read_text(encoding='utf-8'))
    assert len(data['files']) == data['file_count']
    assert sum(r['bytes'] for r in data['files']) == data['total_bytes']
    for row in data['files']: check(path.parent, row)
    return data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seal', action='store_true')
    args = parser.parse_args()
    previous_path = ROOT / 'WALK_PHYSICS_CHECKPOINT.json'
    assert sha(previous_path) == PREVIOUS_SHA
    previous = json.loads(previous_path.read_text(encoding='utf-8'))
    for row in previous['files']: check(ROOT, row)
    proc = subprocess.run([sys.executable, '-B', str(ROOT / 'verify_walk_physics.py')], capture_output=True,
        text=True, timeout=30, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    assert proc.returncode == 0, proc.stderr
    prior = json.loads(proc.stdout)
    assert prior['status'] == 'pass' and prior['manifest_sha256'] == PREVIOUS_SHA
    evidence_path = ROOT / 'native_prototype/runtime_evidence/2026-09-11_walk_hardware/checkpoint.json'
    assert sha(evidence_path) == EVIDENCE_SHA
    evidence = check_inner(evidence_path)
    if args.seal:
        assert not MANIFEST.exists(), 'Preserve this checkpoint; create a new milestone for later work.'
        for name in ('collision_skitter/SOURCE_REVIEW.md', 'collision_skitter/INDEPENDENT_AUDIT.md',
                     'skitter_xbox_link/SKITTER_LINK_REVIEW.md', 'skitter_xbox_link/INDEPENDENT_FIXTURE_AUDIT.md',
                     'skitter_xbox_link/INDEPENDENT_TARGET_AUDIT.md'):
            assert (ROOT / 'native_prototype' / name).is_file(), 'Final review is missing: ' + name
        host_folder = ROOT / 'native_prototype/collision_skitter'
        host_audit = json.loads((host_folder / 'independent_audit.json').read_text(encoding='utf-8'))
        assert host_audit['status'] == 'pass' and host_audit['mismatches'] == 0
        assert sha(host_folder / 'audit_skitter.py') == host_audit['script_sha256']
        assert sha(host_folder / 'bin/collision_skitter.exe') == host_audit['executable_sha256']
        assert sha(host_folder / 'SOURCE_CONTRACT.json') == host_audit['source_contract_sha256']
        target_folder = ROOT / 'native_prototype/skitter_xbox_link'
        target_audit = json.loads((target_folder / 'independent_target_audit.json').read_text(encoding='utf-8'))
        assert target_audit['status'] == 'pass' and target_audit['mismatches'] == 0
        assert sha(target_folder / 'audit_target_link.py') == target_audit['script_sha256']
        assert sha(target_folder / 'bin/default.xbe') == target_audit['xbe_sha256']
        fixture_audit = json.loads((target_folder / 'independent_fixtures.json').read_text(encoding='utf-8'))
        assert fixture_audit['status'] == 'pass' and fixture_audit['mismatches'] == 0
        assert sha(target_folder / 'audit_fixtures.py') == fixture_audit['script_sha256']
        assert sha(target_folder / 'fixtures.bin') == fixture_audit['fixtures_sha256']
        assert sha(target_folder / 'fixtures.json') == fixture_audit['metadata_sha256']
        milestones = []
        for name in PROJECTS:
            folder = ROOT / 'native_prototype' / name
            checkpoint = folder / 'checkpoint.json'
            assert not checkpoint.exists(), str(checkpoint)
            files = [entry(p, folder) for p in sorted(folder.rglob('*')) if p.is_file() and '__pycache__' not in p.parts]
            data = {'scope': name + ' finite diagnostic with reviewed source and independent checks',
                'file_count': len(files), 'total_bytes': sum(r['bytes'] for r in files), 'files': files,
                'original_execution': False, 'new_xbox_execution': False}
            checkpoint.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
            check_inner(checkpoint)
            milestones.append({'name': name, 'manifest': entry(checkpoint, ROOT)})
        data = {'scope': 'Collision ray sliding helper and separate Xbox diagnostic, with prior preservation',
            'previous_manifest_sha256': PREVIOUS_SHA, 'walking_hardware_evidence_sha256': EVIDENCE_SHA,
            'milestones': milestones, 'files': [entry(ROOT / name, ROOT) for name in
                ('SKITTER_REPORT.md', 'verify_skitter.py', 'inspect_skitter.py', 'prepare_skitter_audit.py')],
            'original_iso_rehashed': False, 'original_execution': False, 'new_xbox_execution': False}
        MANIFEST.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    current = json.loads(MANIFEST.read_text(encoding='utf-8'))
    assert current['previous_manifest_sha256'] == PREVIOUS_SHA and current['walking_hardware_evidence_sha256'] == EVIDENCE_SHA
    count = total_bytes = 0
    for milestone in current['milestones']:
        row = milestone['manifest']
        check(ROOT, row)
        inner = check_inner(ROOT / row['path'])
        count += inner['file_count'] + 1
        total_bytes += inner['total_bytes'] + row['bytes']
    for row in current['files']:
        check(ROOT, row)
        count += 1
        total_bytes += row['bytes']
    print(json.dumps({'status': 'pass', 'new_files_checked': count, 'new_bytes_checked': total_bytes,
        'preserved_walking_files': prior['new_files_checked'],
        'preserved_continuation_files': prior['preserved_continuation_files'],
        'preserved_morning_files': prior['preserved_morning_files'],
        'preserved_camera_evidence_files': prior['preserved_camera_evidence_files'],
        'preserved_walking_evidence_files': evidence['file_count'], 'mismatches': 0,
        'manifest_sha256': sha(MANIFEST), 'rebuild_or_original_or_target_execution': False}))


if __name__ == '__main__': main()
