"""Stage the two local folders and generate a private Xbox disc image."""
from pathlib import Path
import argparse
import os
import shutil
import subprocess
from tempfile import TemporaryDirectory
from build import HERE, DIST, XISO, BUILD
from community import install_defaults, defaults

def host_binaries():
    server=HERE/'server'
    return {
        'session.exe':HERE/'host/target/release/session.exe',
        'gameserver.exe':server/'local/gameserver.exe',
        'initial.db':server/'local/eqoa.db',
        'decomp-license.txt':HERE/'references/eqoa-decomp/LICENSE',
    }

def pc():
    dst=DIST/'PC'
    dst.mkdir(exist_ok=True,parents=True)
    install_defaults(dst)
    for name,src in host_binaries().items():
        shutil.copyfile(src,dst/name)
    shutil.copyfile(HERE/'README.md',dst/'README.md')
    print('PC host folder',dst)

def player_files():
    """Give the Xbox disc and folder exactly the same runtime files."""
    root=DIST/'EQOA'
    files=['default.xbe','client.xbe','movies/eqoa.pss']
    files.extend('data/'+name for name in (
        'actors.ani actors.frm actors.geo actors.idx actors.pfi actors.pfm actors.pfx actors.tex '
        'bolt.mat sky.geo sky.idx sky.tex sounds.bin sounds.idx spells.bin spells.idx ui.pix title.ui weather.bin'
    ).split())
    files.extend(f'data/w{i}.{ext}' for i in range(7) for ext in 'evt geo grid idx map pfx tex'.split())
    for item in (HERE/'content/music.tsv').read_text().splitlines():
        _,name,size=item.split('\t')
        parts=name.replace('\\','/').split('/')
        if (parts[0] not in ('MUSIC0','MUSIC1','BGM') or '..' in parts
                or not name.endswith('.BGM')):raise ValueError('Bad music inventory entry')
        if parts[0]=='BGM':parts[0]='bgm'
        path=root.joinpath(*parts)
        if path.stat().st_size!=int(size):raise ValueError('Incomplete music asset '+name)
        files.append('/'.join(parts))
    for name in sorted(files):
        path=root/name
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError('Not an installed Xbox asset '+name)
        yield path


def image():
    BUILD.mkdir(exist_ok=True)
    new=BUILD/'EQOA-Frontiers.new.iso'
    if new.exists():
        raise FileExistsError(f'Previous unfinished build exists at {new}')
    with TemporaryDirectory(dir=BUILD,prefix='xiso-') as stage, (BUILD/'package.log').open('wb') as log:
        for src in player_files():
            path=Path(stage)/src.relative_to(DIST/'EQOA')
            path.parent.mkdir(exist_ok=True)
            shutil.copyfile(src,path)
        subprocess.run([XISO,'-m','-c',stage,new],stdout=log,stderr=subprocess.STDOUT,check=True)
    target=DIST/'EQOA-Frontiers.iso'
    os.replace(new,target)
    print('Xbox disc image',target,target.stat().st_size,'bytes')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--folders-only',action='store_true')
    p.add_argument('--xbox-only',action='store_true')
    args=p.parse_args()
    if not args.xbox_only:pc()
    if not args.folders_only:image()
