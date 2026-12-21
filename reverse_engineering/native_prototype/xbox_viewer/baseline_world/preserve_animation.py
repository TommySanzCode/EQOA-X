"""Preserve the audited animation build before adding recovered base textures."""
from pathlib import Path
import hashlib
import json
import shutil

HERE = Path(__file__).resolve().parent
EXPECTED = '7c1cbe538ad51fbd48508b8a52fa032db837b70d46de03ad6505dbcb93084db6'


def preserve():
    destination = HERE / 'baseline_animation'
    if destination.exists():
        manifest = json.loads((destination / 'baseline_manifest.json').read_text())
        assert manifest['original_xbe_sha256'] == EXPECTED
        for item in manifest['files']:
            assert hashlib.sha256((destination/item['path']).read_bytes()).hexdigest() == item['sha256']
        return
    xbe = (HERE/'bin/default.xbe').read_bytes()
    assert len(xbe) == 770048 and hashlib.sha256(xbe).hexdigest() == EXPECTED
    files = [p for p in HERE.rglob('*') if p.is_file()
             and p.relative_to(HERE).parts[0] not in ('baseline_static', 'baseline_animation')]
    assert len(files) < 200 and sum(p.stat().st_size for p in files) < 32*1024*1024
    destination.mkdir()
    manifest = {'purpose': 'Audited animation XBE and project inputs/reports before base-texture milestone',
                'original_xbe_sha256': EXPECTED, 'older_static_snapshot': '../baseline_static', 'files': []}
    for source in files:
        relative = source.relative_to(HERE)
        target = destination/relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        data = source.read_bytes()
        assert target.read_bytes() == data
        manifest['files'].append({'path': relative.as_posix(), 'bytes': len(data),
                                  'sha256': hashlib.sha256(data).hexdigest()})
    (destination/'baseline_manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({'baseline': str(destination), 'files': len(files),
                      'bytes': sum(f['bytes'] for f in manifest['files'])}))


if __name__ == '__main__':
    preserve()
