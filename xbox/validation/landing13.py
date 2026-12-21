"""Find nearby level terrain in the stock seed using the upstream threat rules."""
import sys,subprocess,json
from pathlib import Path
X=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(X/'server'))
import build_world as w, host_run
base=X/'server/local/eqoa-server'
out=X/'validation/runs/economy13'
host=host_run.directory(X/'validation/runs'/sys.argv[1])
p=base/'internal/handlers/teleporter_real_test.go'
mark='if n := creatures(dest.World, dest.X, dest.Y, dest.Z); n > 0 {'
code="""
found:
 for d:=1; d<=36; d++ {
  for j:=0; j<32; j++ {
   angle:=float64(j)*math.Pi/16
   dx,dz:=float32(math.Sin(angle)),float32(math.Cos(angle))
   y,ok:=dest.Y,true
   for k:=1;k<=d;k++ {
    x,z:=dest.X+dx*float32(k),dest.Z+dz*float32(k)
    fy,on:=g.Floor(dest.World,x,y,z)
    if !on || math.Abs(float64(y-fy))>0.65 {ok=false;break}
    y=fy
    if f,exists:=env.Flags(dest.World,x,y+0.5,z);exists&&f!=0 {ok=false;break}
   }
   if !ok {continue}
   x,z:=dest.X+dx*float32(d),dest.Z+dz*float32(d)
   if creatures(dest.World,x,y,z)!=0||math.Hypot(float64(x-sp.bx),float64(z-sp.bz))<53 {continue}
   for _,a:=range w.NPCs{
    if a.World==dest.World&&a.NPCType&0x80==0&&!a.Dead&&!a.SpawnOnly&&!a.Temporary&&a.Level>=10&&math.Hypot(float64(x-a.SpawnX),float64(z-a.SpawnZ))<33&&math.Abs(float64(a.SpawnY-y))<12 {ok=false;break}
   }
   if ok {t.Logf("CANDIDATE %s: %.3f %.3f %.3f offset %d",sp.label,x,y,z,d);break found}
  }
 }
"""
assert mark in p.read_text()
survey=out/'survey_test.go'
survey.write_text(p.read_text().replace(mark,mark+code))
patch=out/'survey-overlay.json'
patch.write_text(json.dumps({'Replace':{str(p):str(survey),str(p.parent/'questmarks_perf_real_test.go'):''}}))
go,env=w.tools(False,True)
env.update(EQOA_REAL_DB=str(host/'initial.db'),EQOA_GROUND_DIR=str(host/'worlds/ground'))
with (out/'survey.log').open('wb') as f:
 subprocess.run([go,'test','-overlay='+str(patch),'-mod=readonly','-buildvcs=false','-v','-run','^TestRealTeleporterLandings$','./internal/handlers'],cwd=base,env=env,stdout=f,stderr=subprocess.STDOUT)
lines=(out/'survey.log').read_text(errors='replace').splitlines()
candidates=[line for line in lines if 'CANDIDATE' in line]
print(candidates or lines[:5])
