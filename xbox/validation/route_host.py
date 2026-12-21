"""Local validation helper. Build only inside a stopped, private_host.py lab."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time
from host_run import directory

HERE=Path(__file__).resolve().parent
CACHE=HERE.parent/'server/local'

def build(root):
    host=directory(root)
    if (root/'test.pid').exists():raise RuntimeError("Stop the isolated server first")
    local=root/'Frontiers-Server-Source/server/local'
    server=local/'eqoa-server'
    source=server/'cmd/gameserver'
    changes=json.loads((local/'host-overlay.json').read_text())['Replace']
    main=Path(changes[str(source/'main.go')])
    if not main.resolve().is_relative_to(local):raise ValueError('Different source tree')
    body=main.read_text(encoding='utf-8')
    hook='stop := xboxStart(sigChan)'
    if body.count(hook)!=1:raise ValueError('Changed host start')
    f=root/'route-main.go'
    f.write_text(body.replace(hook,hook+'\n        go routeHost(gameWorld,sessionMgr)'),encoding='utf-8')
    changes[str(source/'main.go')]=str(f)
    # Build 04 exposes a bool visitor. Later revisions visit every session.
    hookfile=HERE/'route_host.go'
    if 'sm.ForEach(func(sess *session.Session) bool' in (server/'internal/handlers/webteleport.go').read_text(encoding='utf-8'):
        hookbody=hookfile.read_text().replace('func(s *session.Session) {','func(s *session.Session) bool {')
        hookfile=root/'route-visitor.go'
        hookfile.write_text(hookbody.replace('\n\t})','\n\t\treturn true\n\t})'),encoding='utf-8')
    changes[str(source/'route_host.go')]=str(hookfile)
    patch=root/'route-host.json'
    patch.write_text(json.dumps(dict(Replace=changes)),encoding='utf-8')
    env=dict(os.environ,GOTOOLCHAIN='local',GOENV='off',GOWORK='off',GOFLAGS='',CGO_ENABLED='0',
        GOMODCACHE=str(CACHE/'mod'),GOCACHE=str(CACHE/'cache'),GOPATH=str(CACHE/'gopath'),
        GOPROXY='off',GOROOT=str(CACHE/'go'))
    subprocess.run([CACHE/'go/bin/go.exe','build','-overlay='+str(patch),'-mod=readonly','-buildvcs=false',
                    '-trimpath','-o',host/'gameserver-updated.exe','./cmd/gameserver'],cwd=server,env=env,check=True)

def move(root,world,point):
    d=directory(root)
    if not (root/'test.pid').exists():raise RuntimeError('Start the local test server with --candidate')
    result=d/'route.result'
    send=d/'route.json'
    tmp=d/'route.prepare'
    if send.exists() or (d/'route.active').exists():raise RuntimeError('Prior request outstanding')
    result.unlink(missing_ok=True)
    x,y,z=point
    with tmp.open('x') as fp:json.dump(dict(world=world,x=x,y=y,z=z),fp,allow_nan=False)
    tmp.rename(send)
    for _ in range(100):
        time.sleep(.05)
        # The local writer can still own the file when the directory
        # entry first appears. Retry that read without resending the move.
        try:status=result.read_text()
        except (FileNotFoundError,PermissionError):continue
        if not status:continue
        if status!='sent':raise ValueError(status)
        return
    send.unlink(missing_ok=True)
    raise TimeoutError('Is the private route host running?')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--build',action='store_true')
    g.add_argument('--world',type=int,choices=range(6))
    p.add_argument('point',nargs='*',type=float)
    a=p.parse_args()
    root=a.root.resolve()
    if a.build:build(root)
    else:move(root,a.world,a.point)
