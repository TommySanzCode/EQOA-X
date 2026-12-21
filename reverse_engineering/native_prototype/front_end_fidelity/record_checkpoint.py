"""Record once, or verify read-only, the original frontend recovery boundary."""
import argparse
import datetime
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CHECKPOINT = HERE / 'fidelity_checkpoint.json'
EXCLUDED_PREFIXES = ('source_work/cache/', 'source_work/settings/',
                     'source_work/ghidra_project/', 'asset_work/runtime/')

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def included(path):
    rel = path.relative_to(HERE).as_posix()
    return (path.is_file() and path != CHECKPOINT and '__pycache__' not in path.parts
            and not any(rel.startswith(prefix) for prefix in EXCLUDED_PREFIXES))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--create', action='store_true')
    args = parser.parse_args()
    if args.create:
        if CHECKPOINT.exists():
            raise SystemExit('Refusing to overwrite an existing checkpoint.')
        old = subprocess.run([sys.executable, '-B', str(ROOT / 'native_prototype/main_menu/verify_release.py')],
                             cwd=ROOT, text=True, capture_output=True, check=True,
                             creationflags=subprocess.CREATE_NO_WINDOW)
        preservation = json.loads(old.stdout)
        (HERE / 'previous_menu_preservation.json').write_text(json.dumps(preservation, indent=2) + '\n')
        # Preserve the accepted user requirement even if the project-level living
        # notes are updated during a later implementation milestone.
        (HERE / 'accepted_requirements.md').write_bytes((ROOT / 'PORT_FIDELITY_REQUIREMENTS.md').read_bytes())
        paths = sorted((p for p in HERE.rglob('*') if included(p)),
                       key=lambda p: p.relative_to(HERE).as_posix())
        files = [{'path': p.relative_to(HERE).as_posix(), 'bytes': p.stat().st_size,
                  'sha256': sha(p)} for p in paths]
        data = {'schema': 'EQOA_FRONTEND_FIDELITY_CHECKPOINT1',
                'recorded_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                'scope': 'Original frontend recovery, portable native helpers, host evidence and compile-only Xbox check. Not a completed frontend or XBE.',
                'excluded_prefixes': list(EXCLUDED_PREFIXES),
                'exclusion_reason': 'Regenerable analysis caches/databases/settings and copied tool runtime, not deliverable source/evidence.',
                'files': files, 'bytes': sum(f['bytes'] for f in files),
                'previous_menu_checkpoint_sha256': sha(ROOT / 'native_prototype/main_menu/checkpoint.json'),
                'new_xbe': False, 'ps2_runtime_observed': False, 'xbox_runtime_observed': False}
        CHECKPOINT.write_text(json.dumps(data, indent=2) + '\n')
    data = json.loads(CHECKPOINT.read_text())
    errors = []
    for record in data['files']:
        p = HERE / record['path']
        if (not p.is_file() or p.stat().st_size != record['bytes'] or sha(p) != record['sha256']):
            errors.append(record['path'])
    if errors:
        raise SystemExit('FAIL: ' + ', '.join(errors))
    print(json.dumps({'status': 'PASS', 'files_verified': len(data['files']),
                      'bytes_verified': data['bytes'], 'checkpoint_sha256': sha(CHECKPOINT),
                      'new_xbe': False, 'ps2_runtime_observed': False,
                      'xbox_runtime_observed': False}, indent=2))

if __name__ == '__main__':
    main()
