"""Verify and preserve the complete textured checkpoint before adding room 206."""
from pathlib import Path
import hashlib
import json
import shutil

HERE = Path(__file__).resolve().parent
EXPECTED = 'bb2bf294aa4430fbb23afb8754fdbfb549f4c079a3450f6fef6242e9d266ed3e'


def preserve():
    destination = HERE/'baseline_textured'
    if destination.exists():
        manifest = json.loads((destination/'baseline_manifest.json').read_text())
        assert manifest['original_xbe_sha256'] == EXPECTED
        for item in manifest['files']:
            data = (destination/item['path']).read_bytes()
            assert len(data) == item['bytes'] and hashlib.sha256(data).hexdigest() == item['sha256']
        return manifest
    checkpoint = json.loads((HERE/'texture_checkpoint.json').read_text())
    assert checkpoint['xbe_sha256'] == EXPECTED and checkpoint['xbe_bytes'] == 937984
    assert len(checkpoint['files']) == 74
    for item in checkpoint['files']:
        data = (HERE/item['path']).read_bytes()
        assert len(data) == item['bytes'] and hashlib.sha256(data).hexdigest() == item['sha256'], item['path']
    files = [p for p in HERE.rglob('*') if p.is_file() and
             p.relative_to(HERE).parts[0] not in ('baseline_static','baseline_animation','baseline_textured')]
    assert len(files) < 200 and sum(p.stat().st_size for p in files) < 32*1024*1024
    manifest = {'purpose':'Complete audited textured animation project before room-206 addition',
                'original_xbe_sha256':EXPECTED,'original_xbe_bytes':937984,
                'verified_texture_checkpoint_files':74,
                'older_snapshots':['../baseline_static','../baseline_animation'],'files':[]}
    destination.mkdir()
    for source in files:
        relative = source.relative_to(HERE)
        target = destination/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source,target)
        data = source.read_bytes()
        assert target.read_bytes() == data
        manifest['files'].append({'path':relative.as_posix(),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
    (destination/'baseline_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    return manifest


if __name__ == '__main__':
    m = preserve()
    print(json.dumps({'baseline':'baseline_textured','files':len(m['files']),
                      'bytes':sum(f['bytes'] for f in m['files']),'verified_checkpoint_files':74}))
