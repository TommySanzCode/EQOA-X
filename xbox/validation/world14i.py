"""Build only the 14i Windows world. Preserve all other release binaries."""
from pathlib import Path
import sys,subprocess
q=Path(__file__).resolve().parent
sys.path.insert(0,str(q.parent/'server'))
import build_world as world
go,env=world.tools(offline=True)
server=world.LOCAL/'eqoa-server'
output=q/'runs/field14i/gameserver.exe'
output.parent.mkdir(exist_ok=True)
subprocess.run([go,'build','-overlay='+str(world.overlay(server,True)),'-mod=readonly','-buildvcs=false','-trimpath','-o',output,'./cmd/gameserver'],env=env,cwd=server,check=True)
print(output,output.stat().st_size)
