"""Freeze one build beside development output, without copying live PC settings or saves."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import shutil
from zipfile import ZipFile
from build import DIST,HERE

def snapshot(label,source=DIST):
    if not label.isascii() or not label.isdigit():
        raise ValueError("Use a number for the playtest label.")
    # A rebuild of just one program can leave an old client or launch
    # program alongside new shared source. Catch that before reserving a label.
    for name in ('boot','client'):
        summary=json.loads((HERE/'build'/(name+'.json')).read_text(encoding='utf-8'))
        for path,digest in summary['sources'].items():
            if sha256((HERE.parent/path).read_bytes()).hexdigest()!=digest:
                raise ValueError(f'Rebuild {name} after the change to {path}')
        if not (HERE/'build'/(name+'.map')).is_file():raise FileNotFoundError(name+'.map')
    root=DIST/'playtests'
    root.mkdir(parents=True,exist_ok=True)
    folder=root/('Build-'+label)
    if folder.exists():
        raise FileExistsError(f'Choose a new number. {folder} is reserved for an earlier build.')
    folder.mkdir()
    build=folder
    pending=folder/'BUILD-IN-PROGRESS.txt'
    with pending.open('x',encoding='ascii') as state:
        print("Files are still being prepared. Use this build only when this notice disappears.",file=state,flush=True)
        artifacts=['Frontiers-Xbox.zip','EQOA-Frontiers.iso','Frontiers-Host-Windows.zip',
                   'Frontiers-Community-Host-Windows.zip','Frontiers-Server-Source.zip']
        with (build/'SHA256SUMS.txt').open('w',encoding='ascii') as record:
            for name in artifacts:
                print('Freezing',name,flush=True)
                digest=sha256()
                with (source/name).open('rb') as src,(build/name).open('xb') as dst:
                    while data:=src.read(1024*1024):
                        dst.write(data)
                        digest.update(data)
                print(digest.hexdigest(),name,sep='  ',file=record)
        # Expand only our new, allow-listed distribution archives.
        for name in ['Frontiers-Host-Windows.zip','Frontiers-Xbox.zip']:
            with ZipFile(build/name) as bundle:
                for member in bundle.infolist():
                    if member.filename.split('/')[0] in ('EQOA','Frontiers-Host'):
                        bundle.extract(member,build)
        for title in ['PLAYING.md','HOSTING.md','SOURCES.md','PROTOCOL.md','REPORT.txt']:
            shutil.copyfile(HERE/title,build/title)
        shutil.copyfile(HERE/'PLAYTEST.md',build/'START-HERE.md')
        with (build/'START-HERE.txt').open('w',encoding='utf-8') as intro:
            print((HERE/'PLAYTEST.md').read_text(encoding='utf-8').replace('**',''),file=intro)
        meta=build/'build-details'
        meta.mkdir()
        for name in ('boot.json','client.json'):
            summary=json.loads((HERE/'build'/name).read_text(encoding='utf-8'))
            (meta/name).write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
        for name in ('boot.map','client.map'):
            shutil.copyfile(HERE/'build'/name,meta/name)
    pending.unlink()
    print('Playtest files are in',folder)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('number')
    snapshot(p.parse_args().number)
