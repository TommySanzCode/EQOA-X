"""Build just the Xbox community host from the host source bundle or this workspace."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import gzip
import os
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE/'server'))
from prepare import SERVER_DIR, LOCAL, WORLD_GZ as DB_GZ, WORLD_SHA as DB_SHA, archive, digest, require
from build_world import build, tools

SUFFIX = '.exe' if os.name=='nt' else ''

def seed(path, offline):
    if path.exists():
        print('Keeping existing seed', path)
        return
    src = LOCAL/'eqoa.db'
    if src.is_file() and digest(src)==DB_SHA:
        shutil.copyfile(src,path)
    else:
        blob=archive(DB_GZ, not offline)
        with TemporaryDirectory(dir=path.parent) as scratch:
            tmp=Path(scratch)/'seed'
            with gzip.open(blob,'rb') as z, tmp.open('xb') as dst:
                shutil.copyfileobj(z,dst)
            require(digest(tmp)==DB_SHA,'Unexpected database. Stopped before installation.')
            tmp.rename(path)

def run_tools(output, iso, offline):
    go,env=tools(True,offline)
    env.update(GOMEMLIMIT='3GiB')
    server=SERVER_DIR
    for cmd in ('modelbake','groundbake'):
        subprocess.run([go,'build','-mod=readonly','-buildvcs=false','-trimpath',
            '-o',LOCAL/(cmd+SUFFIX),'./cmd/'+cmd],cwd=server,check=True,env=env)
    with TemporaryDirectory(dir=output) as scratch:
        dst=Path(scratch)/'worlds'
        dst.mkdir()
        for cmd,flag,name in [('modelbake','-out','models.txt'),('modelbake','-swings','swings.txt'),
                              ('groundbake','-out','ground')]:
            subprocess.run([LOCAL/(cmd+SUFFIX),'-iso',iso,flag,dst/name],check=True,env=env)
        dst.rename(output/'worlds')

def defaults():
    server=HERE/'server'
    client=HERE/'references/eqoa-rust-client-vanilla'
    files = {
        'config.yaml':server/'config.yaml','host.ini':server/'host.ini',
        'HOSTING.md':HERE/'HOSTING.md','SOURCES.md':HERE/'SOURCES.md',
        'LICENSE':SERVER_DIR/'LICENSE','NOTICE':SERVER_DIR/'NOTICE',
        'client-license.txt':client/'LICENSE','client-notice.txt':client/'NOTICE',
        'esf-license.txt':LOCAL/'go-eqoa-esf-tools/LICENSE',
        'esf-notice.txt':LOCAL/'go-eqoa-esf-tools/NOTICE',
    }
    if SUFFIX:
        for name in ('Start-Server.cmd','Start-Session.ps1','Start-World.ps1','Backup-World.cmd','Restore-World.cmd'):
            files[name]=server/name
    return files

def install_defaults(dst):
    for name, path in defaults().items():
        target=dst/name
        if name in ('config.yaml','host.ini') and target.exists():
            target=target.with_suffix('.example'+target.suffix)
        shutil.copyfile(path,target)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=HERE/'dist/PC')
    parser.add_argument('--iso',type=Path,help='optional operator-owned Frontiers PS2 image for server data')
    parser.add_argument('--offline',action='store_true',help='use cached dependencies and seed only')
    options=parser.parse_args()
    dst=options.out.resolve()
    dst.mkdir(parents=True,exist_ok=True)
    if options.iso:
        if not options.iso.is_file():parser.error('ISO file unavailable')
        if (dst/'worlds').exists():parser.error('Choose an empty output for a new worlds directory')
    world=build(system=True,offline=options.offline)
    args=['cargo','build','--locked','--release','--bin','session']
    if options.offline:args.append('--offline')
    subprocess.run(args,cwd=HERE/'host',check=True)
    listener=HERE/'host/target/release'/('session'+SUFFIX)
    for src in (world,listener):
        shutil.copy2(src,dst/src.name)
    install_defaults(dst)
    seed(dst/'initial.db',options.offline)
    if options.iso:run_tools(dst,options.iso.resolve(),options.offline)
    print('Community server files in',dst)
    print('Start the server with',dst/world.name)
if __name__=='__main__':main()
