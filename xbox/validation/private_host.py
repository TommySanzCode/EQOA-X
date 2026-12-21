"""Stage an isolated release host without interfering with a running community."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse,hashlib,json,os,shutil,subprocess,sys,tempfile,zipfile
HERE=Path(__file__).resolve().parent
X=HERE.parent
OSGO=X/'server/local'
PORTS={'9735':'29735','10070':'30070'}
def adjust(path):
    data=path.read_text(encoding='utf-8')
    for src,dst in PORTS.items():
        if src not in data:raise ValueError(f'{path} needs {src}')
        data=data.replace(src,dst)
    path.write_text(data,encoding='utf-8')
def prepare(pack,source=None,*,cargo_cache='lab-cargo'):
    if not cargo_cache.startswith('lab-cargo') or not cargo_cache.replace('-','').isalnum():
        raise ValueError('Use a dedicated private host build directory')
    path=Path(tempfile.mkdtemp(prefix='local-',dir=HERE/'runs'))
    print(path,flush=True)
    with zipfile.ZipFile(source or pack/'Frontiers-Server-Source.zip') as archive:
        archive.extractall(path)
    root=path/'Frontiers-Server-Source'
    with zipfile.ZipFile(pack/'Frontiers-Host-Windows.zip') as archive:
        for f in archive.namelist():
            if f.startswith('Frontiers-Host/worlds/') or Path(f).name in ('initial.db','config.yaml','host.ini'):
                archive.extract(f,path)
    dst=path/'Frontiers-Host'
    # export imports community.build_world in the caller. Never reuse its
    # production bridge when preparing a private world.
    server_dir=root/'server'
    adjust(root/'server/bridge/xbox.go')
    adjust(root/'host/src/bin/session.rs')
    adjust(dst/'config.yaml')
    config=dst/'host.ini'
    config.write_text(config.read_text().replace('bind = 0.0.0.0','bind = 127.0.0.1').replace('port = 20744','port = 30744').replace('lan_discovery = true','lan_discovery = false').replace('name = Frontiers','name = Local Test'),encoding='utf-8')
    server=root/'server/local/eqoa-server'
    script="from pathlib import Path;from build_world import overlay;print(overlay(Path('local/eqoa-server').resolve(),True))"
    patch=Path(subprocess.check_output([sys.executable,'-B','-c',script],cwd=server_dir,text=True).strip())
    if not patch.resolve().is_relative_to(server_dir.resolve()) or not any(
            Path(p).resolve()==(server_dir/'bridge/xbox.go').resolve()
            for p in json.loads(patch.read_text())['Replace'].values()):
        raise RuntimeError('The isolated host must use its own port configuration')
    cargo='cargo +stable-x86_64-pc-windows-gnu build --offline --release --locked --bin session'.split()
    go=[str(OSGO/'go/bin/go.exe'),'build','-overlay='+str(patch),'-mod=readonly','-buildvcs=false','-trimpath','-o',str(dst/'gameserver.exe'),'./cmd/gameserver']
    env=dict(os.environ,GOTOOLCHAIN="local",GOENV="off",GOWORK="off",GOFLAGS="",CGO_ENABLED="0",
        GOMODCACHE=str(OSGO/"mod"),GOCACHE=str(OSGO/"cache"),GOPATH=str(OSGO/"gopath"),GOPROXY="off",GOROOT=str(OSGO/"go"),
        RUSTUP_HOME=str(X/'host/local/rustup'),CARGO_TARGET_DIR=str(HERE/'runs'/cargo_cache))
    env["PATH"]=r"C:\msys64\mingw64\bin;"+env['PATH']
    def build(cmd,work,log):
        with (path/log).open('wb') as fp:
            rc=subprocess.run(cmd,cwd=work,stdout=fp,stderr=subprocess.STDOUT,env=env).returncode
        if rc:raise RuntimeError((path/log).read_text(errors='replace')[-1600:])
        print(log,'built',flush=True)
    with ThreadPoolExecutor(2) as pool:
        jobs=[pool.submit(build,go,server,'world.log'),pool.submit(build,cargo,root/'host','rust.log')]
        for j in jobs:j.result()
    shutil.copy2(Path(env['CARGO_TARGET_DIR'])/'release/session.exe',dst/'session.exe')
    (path/'origin.json').write_text(json.dumps(dict(source=pack.name,source_sha256=hashlib.sha256(source.read_bytes()).hexdigest() if source else None,host=str(dst),endpoint='127.0.0.1:30744',only_changes='isolated ports, loopback binding and local display name, discovery disabled'),indent=2))
    print('Isolated host',dst)
    return path
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--build',default='Build-01')
    p.add_argument('--source',type=Path,help='Optional local candidate source ZIP to test with the release world assets')
    args=p.parse_args()
    prepare(X/'dist/playtests'/args.build,args.source)
