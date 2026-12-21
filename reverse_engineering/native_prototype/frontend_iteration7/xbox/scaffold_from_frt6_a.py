"""Copy only verified FRT6-A Xbox/movie source into new FRT7 paths."""
import hashlib
import json
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
PREFIX = 'workspace/native_prototype/frontend_iteration6/'
XBE = 'd9166e0eeb937ff10db10b384ea63011ec6cf0011c13e1ebb191c48add55232c'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    output = PROJECT / 'xbox_scaffold_from_frt6_a.json'
    if output.exists():
        raise FileExistsError(output)
    baseline_path = PROJECT / 'baseline_copy_from_frt6_a.json'
    baseline = json.loads(baseline_path.read_text())
    archive = Path(baseline['source_archive'])
    manifest_path = archive / 'archive.json'
    if sha(manifest_path) != baseline['archive_sha256']:
        raise ValueError('Frozen predecessor archive manifest changed')
    manifest = json.loads(manifest_path.read_text())
    if manifest['xbe_sha256'] != XBE:
        raise ValueError('Wrong predecessor XBE')
    selected = []
    for name, digest in manifest['files'].items():
        if not name.startswith(PREFIX):
            continue
        relative = Path(name[len(PREFIX):])
        if relative.parts[0] == 'xbox':
            if len(relative.parts) != 2 or relative.suffix not in ('.cpp', '.hpp', '.c', '.h', '.py', '.sh'):
                continue
            if relative.name == 'scaffold_from_frt5_f.py':
                continue
        elif relative.parts[0] == 'movie_source':
            if relative.suffix not in ('.cpp', '.hpp', '.c', '.h'):
                continue
        else:
            continue
        source, target = archive / name, PROJECT / relative
        if sha(source) != digest:
            raise ValueError('Archived source changed: ' + name)
        if target.exists() and sha(target) != digest:
            raise ValueError('Never overwrite existing FRT7 work: ' + str(target))
        selected.append((source, target, digest))
    rows = []
    for source, target, digest in selected:
        existed = target.exists()
        if not existed:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        if sha(target) != digest:
            raise ValueError('Source copy verification failed')
        rows.append(dict(source=str(source), target=str(target), sha256=digest, existing_preserved=existed))
    output.write_text(json.dumps(dict(scope='FRT7 Xbox/movie source scaffold only; no target build or run',
        predecessor_xbe_sha256=XBE, archive_manifest=str(manifest_path), archive_manifest_sha256=sha(manifest_path),
        baseline_provenance=str(baseline_path), baseline_provenance_sha256=sha(baseline_path), files=rows), indent=2))
    print(json.dumps(dict(copied=sum(not row['existing_preserved'] for row in rows),
        preserved=sum(row['existing_preserved'] for row in rows), report=str(output)), indent=2))


if __name__ == '__main__':
    main()
