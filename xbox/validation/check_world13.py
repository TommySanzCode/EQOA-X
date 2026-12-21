from pathlib import Path
import sys, subprocess
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'server'))
import build_world as w
base=root/'server/local/eqoa-server'
patch=w.overlay(base,True)
go,env=w.tools(False,True)
path=root/'validation/runs/economy13/host-tests.txt'
path.parent.mkdir(exist_ok=True,parents=True)
# The upstream benchmark unconditionally imports POSIX getrusage.
import json
overlay=json.loads(Path(patch).read_text())
overlay['Replace'][str(base/'internal/handlers/questmarks_perf_real_test.go')]=''
patch=path.with_name("test-overlay.json")
patch.write_text(json.dumps(overlay))
if len(sys.argv)>1:
 import shutil
 sys.path.insert(0,str(root/'validation'))
 import host_run
 host=host_run.directory(root/'validation/runs'/sys.argv[1])
 seed=path.with_name('fixture.db')
 # Raw seed lacks content applied by the server during first startup.
 if host.parent.name.startswith('local-eco13-') and (host/'save/world.db').exists():
  assert not (host.parent/'test.pid').exists()
  shutil.copyfile(host/'save/world.db',seed)
 else:shutil.copyfile(host/'initial.db',seed)
 env.update(EQOA_REAL_DB=str(seed),EQOA_GROUND_DIR=str(host/'worlds/ground'))
with path.open('wb') as out:
 p=subprocess.run([go,'test','-v','-overlay='+str(patch),'-mod=readonly','-buildvcs=false','-run','(?i)(Auction|Coach|Travel|Craft|Blacksmith|Repair|Merchant|Bank|Teleport|Vehicle|Recipe|Experiment)','./internal/database','./internal/handlers'],cwd=base,env=env,stdout=out,stderr=subprocess.STDOUT)
t=path.read_text(errors='replace')
print(t.count('--- PASS'),t.count('--- SKIP'),t[-340:])
sys.exit(p.returncode)
