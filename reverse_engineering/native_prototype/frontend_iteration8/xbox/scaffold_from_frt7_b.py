"""Copy verified FRT7-B sources to FRT8 without replacing existing files.

Native/assets and Xbox/movie phases are separate so ownership can be handed
back before new native work begins. No compiler or emulator is invoked.
"""
from pathlib import Path
import argparse
import hashlib
import json

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
NATIVE = PROJECT.parent
ARCHIVE = NATIVE / 'xemu_test/builds/frt7_b_8b99f2_complete'
EXPECTED_ARCHIVE = '2c2a5aaff283008af4e08b70a4921f3b6dc9bd226cf54fb1f85203161d7f6d24'
EXPECTED_XBE = '8b99f2ad8297d90cd4928c8860aa463a89192fb2b5c6eaaddd475d113f21e1f6'
PREFIX = 'workspace/native_prototype/frontend_iteration7/'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy(phase):
    manifest_path = ARCHIVE / 'archive.json'
    if sha(manifest_path) != EXPECTED_ARCHIVE:
        raise ValueError('Immutable predecessor archive manifest changed')
    manifest = json.loads(manifest_path.read_text())
    if manifest['xbe_sha256'] != EXPECTED_XBE or manifest['build_id'] != 'FRT7-20260912-B-XEMU':
        raise ValueError('Wrong predecessor candidate')
    # Validate the complete sealed archive before copying any source.
    for name, digest in manifest['files'].items():
        path = (ARCHIVE / name).resolve()
        if not path.is_relative_to(ARCHIVE.resolve()) or sha(path) != digest:
            raise ValueError('Immutable predecessor artifact changed: ' + name)
    selected = []
    for name, digest in manifest['files'].items():
        if not name.startswith(PREFIX):
            continue
        rel = name[len(PREFIX):]
        wanted = rel.startswith(('native/', 'assets/')) if phase == 'native' else (
            rel.startswith('movie_source/') or
            (rel.startswith('xbox/') and Path(rel).suffix in ('.c', '.h', '.cpp', '.hpp', '.py', '.sh')
             and '/link_objects/' not in rel and '/objects/' not in rel
             and rel != 'xbox/scaffold_from_frt6_a.py'))
        if wanted:
            selected.append((name, rel, digest))
    if not selected:
        raise ValueError('No source files selected')
    # A resume is allowed only when the already copied bytes are identical.
    for name, rel, digest in selected:
        target = (PROJECT / rel).resolve()
        if not target.is_relative_to(PROJECT.resolve()):
            raise ValueError('Destination escapes FRT8')
        if target.exists() and sha(target) != digest:
            raise ValueError('Preserve existing/newly developed FRT8 file: ' + rel)
    rows = []
    for name, rel, digest in selected:
        target = PROJECT / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            with target.open('xb') as stream:
                stream.write((ARCHIVE / name).read_bytes())
        if sha(target) != digest:
            raise ValueError('Copied bytes failed verification: ' + rel)
        rows.append({'archive_path': name, 'target': rel, 'sha256': digest})
    report = {
        'schema': 1, 'scope': phase + ' source baseline copy only',
        'archive_manifest': str(manifest_path), 'archive_manifest_sha256': EXPECTED_ARCHIVE,
        'predecessor_build_id': manifest['build_id'], 'predecessor_xbe_sha256': EXPECTED_XBE,
        'files': rows, 'copied_files': len(rows),
        'excluded_legacy_scaffold': 'xbox/scaffold_from_frt6_a.py' if phase == 'xbox' else None,
        'built': False, 'emulator_executed': False,
        'dependency_policy': 'Preserve archive-relative local source hierarchy; shared workspace dependencies retain their existing relative paths and are checked by build source pins. No predecessor file is written.'}
    name = 'baseline_copy_from_frt7_b.json' if phase == 'native' else 'xbox_scaffold_from_frt7_b.json'
    path = PROJECT / name
    data = json.dumps(report, indent=2) + '\n'
    if path.exists():
        if path.read_text() != data:
            raise ValueError('Preserve existing baseline provenance')
    else:
        with path.open('x', encoding='utf-8') as stream:
            stream.write(data)
    return {'status': 'copied_verified', 'phase': phase, 'files': len(rows), 'provenance': str(path)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=('native', 'xbox'), required=True)
    print(json.dumps(copy(parser.parse_args().phase)))
