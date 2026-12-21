"""Apply only this port's per-endpoint limiter to the offline lab world."""
from pathlib import Path
import hashlib,json,sys,subprocess
from host_run import directory
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'server'))
import build_world as b

def compile_lab(root):
    dst=directory(root)
    local=root/'Frontiers-Server-Source/server/local'
    server=local/'eqoa-server'
    go,env=b.tools(False,True)
    patch=json.loads((local/'host-overlay.json').read_text())
    candidate=root/'session-overlay.json'
    b.LOCAL=root
    b.xbox_session_keys(server,patch['Replace'])
    candidate.write_text(json.dumps(patch,indent=2))
    exe=dst/'gameserver-updated.exe'
    cmd=[go,'build','-overlay='+str(candidate),'-mod=readonly','-buildvcs=false','-trimpath','-o',exe,'./cmd/gameserver']
    subprocess.run(cmd,cwd=server,env=env,check=True)
    print(exe.name,hashlib.sha256(exe.read_bytes()).hexdigest())
if __name__=='__main__':compile_lab(Path(sys.argv[1]).resolve())
