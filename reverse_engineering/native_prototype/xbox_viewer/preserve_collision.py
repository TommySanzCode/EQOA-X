"""Snapshot the exact completed segment checkpoint before adding sphere probes."""
from pathlib import Path
import hashlib
import json
import shutil

HERE=Path(__file__).resolve().parent
EXPECTED='da9a798f9cd1de5bec3f2584e456856bd5c37017cbb04a848649b9dee2e6524f'


def preserve():
    destination=HERE/'baseline_collision'
    if destination.exists():
        m=json.loads((destination/'baseline_manifest.json').read_text())
        assert m['xbe_sha256']==EXPECTED and len(m['files'])==125
        for item in m['files']:
            data=(destination/item['path']).read_bytes()
            assert len(data)==item['bytes'] and hashlib.sha256(data).hexdigest()==item['sha256'],item['path']
        return m
    checkpoint=json.loads((HERE/'collision_checkpoint.json').read_text())
    assert checkpoint['xbe_sha256']==EXPECTED and checkpoint['xbe_bytes']==1335296
    assert checkpoint['file_count']==len(checkpoint['files'])==124
    entries=list(checkpoint['files']);data=(HERE/'collision_checkpoint.json').read_bytes()
    entries.append({'path':'collision_checkpoint.json','bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
    for item in entries:
        path=Path(item['path'])
        assert not path.is_absolute() and '..' not in path.parts and not path.parts[0].startswith('baseline_')
        data=(HERE/path).read_bytes()
        assert len(data)==item['bytes'] and hashlib.sha256(data).hexdigest()==item['sha256'],item['path']
    destination.mkdir()
    for item in entries:
        source=HERE/item['path'];target=destination/item['path'];target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source,target);assert target.read_bytes()==source.read_bytes()
    m={'purpose':'All124 segment checkpoint pins plus checkpoint before sphere probes',
       'xbe_sha256':EXPECTED,'xbe_bytes':1335296,'files':entries,'file_bytes':sum(x['bytes'] for x in entries),
       'nested_baselines_copied':False}
    (destination/'baseline_manifest.json').write_text(json.dumps(m,indent=2)+'\n',encoding='utf-8')
    return m


if __name__=='__main__':
    m=preserve();print(json.dumps({'files':len(m['files']),'bytes':m['file_bytes'],'xbe_sha256':EXPECTED}))
