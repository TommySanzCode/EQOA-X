"""Stage a private hardware candidate without replacing the development game or an earlier release."""
import argparse,hashlib,json,shutil
from pathlib import Path
import build,boot_build,package,export,playtest
from build import HERE,DIST,BUILD

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def copy(p,d):
    if p.is_symlink() or not p.is_file():raise ValueError(p)
    d.parent.mkdir(parents=True,exist_ok=True)
    with p.open('rb') as src,d.open('xb') as dst:shutil.copyfileobj(src,dst,1024*1024)

def stage(root,ref,host):
    root.mkdir()
    media=(ref/'xbox/dist/EQOA/data').resolve(strict=True)
    record=json.loads((ref.parent/'hard77/build.json').read_text())['media']
    if Path(record['source']).resolve(strict=True)!=media:raise ValueError('Mismatched media')
    hashes=record['files']
    if 'actors.geo' not in hashes or 'w6.geo' not in hashes:raise ValueError('Missing tested geometry')
    # Use exactly the same world and actor streams that entered the GPU tests.
    copied=set()
    for f in package.player_files():
        rel=f.relative_to(DIST/'EQOA')
        if rel.as_posix() in ('default.xbe','client.xbe','data/title.ui'):continue
        if rel.parts[0]=='data' and f.name in hashes:
            f=media/f.name
            copied.add(f.name)
            if digest(f)!=hashes[f.name]:raise ValueError(f)
        copy(f,root/'EQOA'/rel)
    if copied!=set(hashes):raise ValueError('Unstaged media')
    # A graphics-only revision uses the verified server and matching source
    # unchanged. Never read a live host, private configuration or a save.
    checks={name:key for key,name in (line.split('  ') for line in (host/'SHA256SUMS.txt').read_text().splitlines())}
    for leaf in ['Frontiers-Server-Source.zip','Frontiers-Host-Windows.zip','Frontiers-Community-Host-Windows.zip']:
        if checks[leaf]!=digest(host/leaf):raise ValueError(leaf)
        copy(host/leaf,root/leaf)
    for p in BUILD.iterdir():
        if p.is_file():copy(p,root/'previous-build-records'/p.name)
    (root/'assets.json').write_text(json.dumps(hashes,indent=2))
    print('Verified converted media and unchanged host archives.',flush=True)

def make(root,mode,label):
    # Build receipts stay in the usual build directory for playtest.py.
    build.DIST=boot_build.DIST=package.DIST=export.DIST=root
    if mode=='compile':
        boot_build.build()
        build.build()
        for leaf in ['boot.json','client.json','client.map','boot.map']:
            copy(BUILD/leaf,root/'records'/leaf)
    elif mode=='pack':
        for leaf in ['boot.json','client.json','client.map','boot.map']:
            if digest(BUILD/leaf)!=digest(root/'records'/leaf):raise ValueError(leaf)
        for name,key in json.loads((root/'assets.json').read_text()).items():
            if digest(root/'EQOA/data'/name)!=key:raise ValueError(name)
        package.image()
        export.write('Frontiers-Xbox.zip',export.players)
        playtest.snapshot(label,source=root)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['stage','compile','pack'])
    p.add_argument('label')
    p.add_argument('--source',default='compact69')
    p.add_argument('--host',default='04')
    a=p.parse_args()
    if not all(x.isascii() and x.isdigit() for x in (a.label,a.host)) or not a.source.isalnum():
        raise ValueError('Select a new numeric build label and an existing media run')
    runs=HERE/'validation/runs/boot-focus'
    root=runs/('hardware'+a.label)
    if (DIST/'playtests'/('Build-'+a.label)).exists():raise FileExistsError('Release exists')
    if a.mode=='stage':stage(root,runs/a.source,DIST/'playtests'/('Build-'+a.host))
    else:make(root,a.mode,a.label)
