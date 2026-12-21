"""Preserve exactly the verified world checkpoint files, without nested baselines."""
from pathlib import Path
import hashlib
import json
import shutil

HERE=Path(__file__).resolve().parent
EXPECTED='a2445f61ef1d6bc52eb41d022e92aea47b963e64c3f25bbc5007b14eaecb4376'


def preserve():
    destination=HERE/'baseline_world'
    if destination.exists():
        m=json.loads((destination/'baseline_manifest.json').read_text())
        assert m['xbe_sha256']==EXPECTED and len(m['files'])==94
        for item in m['files']:
            data=(destination/item['path']).read_bytes()
            assert len(data)==item['bytes'] and hashlib.sha256(data).hexdigest()==item['sha256'],item['path']
        return m
    checkpoint=json.loads((HERE/'world_checkpoint.json').read_text())
    assert checkpoint['xbe_sha256']==EXPECTED and checkpoint['xbe_bytes']==1277952
    assert checkpoint['file_count']==len(checkpoint['files'])==93
    entries=list(checkpoint['files'])
    data=(HERE/'world_checkpoint.json').read_bytes()
    entries.append({'path':'world_checkpoint.json','bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
    for item in entries:
        path=Path(item['path'])
        assert not path.is_absolute() and '..' not in path.parts and not path.parts[0].startswith('baseline_')
        data=(HERE/path).read_bytes()
        assert len(data)==item['bytes'] and hashlib.sha256(data).hexdigest()==item['sha256'],item['path']
    destination.mkdir()
    for item in entries:
        source=HERE/item['path'];target=destination/item['path']
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source,target)
        assert target.read_bytes()==source.read_bytes()
    m={'purpose':'Exact 93-file verified world checkpoint plus checkpoint before fixed collision probes',
       'xbe_sha256':EXPECTED,'xbe_bytes':1277952,'files':entries,
       'file_bytes':sum(x['bytes'] for x in entries),'nested_baselines_copied':False}
    (destination/'baseline_manifest.json').write_text(json.dumps(m,indent=2)+'\n',encoding='utf-8')
    return m


if __name__=='__main__':
    m=preserve();print(json.dumps({'files':len(m['files']),'bytes':m['file_bytes'],'xbe_sha256':EXPECTED}))
