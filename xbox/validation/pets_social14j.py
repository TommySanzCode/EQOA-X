"""Focused, offline community world checks used by 14j's W05 review."""
from pathlib import Path
import sys, subprocess
q=Path(__file__).resolve().parent
sys.path.insert(0,str(q.parent/'server'))
import build_world as world
go,env=world.tools(offline=True)
server=world.LOCAL/'eqoa-server'
overlay=world.LOCAL/'host-overlay.json'
tests=['ThePetCommands','ThePetsStance','AnAggressivePetDefendsItsGroup',
       'APetTakesItsGroupsFights','APetAssistsWithin30','ThePetGoesWithItsOwner','ThePetIsToldAgain']
cmd=[go,'test','-mod=readonly','-buildvcs=false','-overlay='+str(overlay),'-vet=off','-count=1','-v',
     '-run','^Test('+'|'.join(tests)+')$','./internal/entity']
run=subprocess.run(cmd,cwd=server,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
out=run.stdout.decode('utf8','replace')
if run.returncode:
    print(out[-1600:])
    raise SystemExit(run.returncode)
for name in tests:
    assert '--- PASS: Test'+name+' (' in out,name
    print('PASS Test'+name)

