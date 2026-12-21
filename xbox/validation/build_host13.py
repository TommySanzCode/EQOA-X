"""Compile the two Windows host programs using local, offline dependencies."""
from pathlib import Path
import sys, shutil, os, subprocess, json, argparse
X=Path(__file__).resolve().parents[1]
Q=X/'validation'
L=X/'server/local'
def build(folder, source, private=False, go=True):
    folder.mkdir(exist_ok=True,parents=True)
    env=dict(os.environ,RUSTUP_HOME=str(X/'host/local/rustup'),CARGO_TARGET_DIR=str(Q/'runs/cargo-offline'),
        GOTOOLCHAIN='local',GOENV='off',GOWORK='off',GOFLAGS='',CGO_ENABLED='0',GOMODCACHE=str(L/'mod'),
        GOCACHE=str(L/'cache'),GOPATH=str(L/'gopath'),GOPROXY='off',GOROOT=str(L/'go'))
    env['PATH']=r'C:\msys64\mingw64\bin;'+env['PATH']
    if go:
        sys.path.insert(0,str(source/'server'))
        from build_world import overlay
        base=source/'server/local/eqoa-server'
        patch=overlay(base,True)
        subprocess.run([L/'go/bin/go.exe','build','-overlay='+str(patch),'-mod=readonly','-buildvcs=false','-trimpath',
                   '-o',folder/'gameserver.exe','./cmd/gameserver'],cwd=base,env=env,check=True)
    subprocess.run('cargo +stable-x86_64-pc-windows-gnu build --offline --release --locked --bin session'.split(),cwd=source/'host',env=env,check=True)
    shutil.copyfile(Path(env['CARGO_TARGET_DIR'])/'release/session.exe',folder/'session.exe')
    if private:
        (folder.parent/'origin.json').write_text(json.dumps(dict(host=str(folder),source='Build-13b lab',endpoint='127.0.0.1:30744')))
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--refresh-lab')
    parser.add_argument('--release-source')
    a=parser.parse_args()
    if a.refresh_lab:
        lab=Q/'runs'/a.refresh_lab
        assert lab.parent==Q/'runs' and lab.name.startswith('local-')
        root=lab/'Frontiers-Server-Source'
        shutil.copyfile(X/'host/src/market.rs',root/'host/src/market.rs')
        build(lab/'Frontiers-Host',root,True,False)
    elif a.release_source:build(Q/'runs/economy13/pc',Path(a.release_source).resolve())
    else:build(Q/'runs/economy13/pc',X)
