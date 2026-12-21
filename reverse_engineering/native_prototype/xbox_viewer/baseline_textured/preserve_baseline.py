"""Preserve the already-audited static Xbox build before animation regeneration."""
from pathlib import Path
import hashlib
import json
import shutil

HERE=Path(__file__).resolve().parent
EXPECTED='ea7258ee17e059914f68513b53a899b3e43423a9deeb0f6d5e4a3ccbc0fe6f21'


def preserve():
    destination=HERE/'baseline_static'
    if destination.exists():
        manifest=json.loads((destination/'baseline_manifest.json').read_text())
        assert manifest['original_xbe_sha256']==EXPECTED
        for item in manifest['files']:
            assert hashlib.sha256((destination/item['path']).read_bytes()).hexdigest()==item['sha256']
        return
    assert hashlib.sha256((HERE/'bin/default.xbe').read_bytes()).hexdigest()==EXPECTED
    files=[p for p in HERE.rglob('*') if p.is_file()]
    assert len(files)<100 and sum(p.stat().st_size for p in files)<20*1024*1024
    destination.mkdir()
    manifest={'purpose':'Immutable copy of the previously verified source-only XBE and project artifacts',
              'original_xbe_sha256':EXPECTED,'files':[]}
    for source in files:
        relative=source.relative_to(HERE);target=destination/relative
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
        data=source.read_bytes();assert target.read_bytes()==data
        manifest['files'].append({'path':relative.as_posix(),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
    (destination/'baseline_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'baseline':str(destination),'files':len(files),'bytes':sum(f['bytes'] for f in manifest['files'])}))


if __name__=='__main__':preserve()
