"""Run the paired world's actual death, resurrection and loot handlers in memory."""
from pathlib import Path
import json, subprocess, sys
q=Path(__file__).resolve().parent
sys.path.insert(0,str(q.parent/'server'))
import build_world as world
go,env=world.tools(offline=True)
server=world.LOCAL/'eqoa-server'
folder=q/'runs/life14j'
folder.mkdir(exist_ok=True,parents=True)
overlay=json.loads(world.overlay(server,True).read_text())
additional=r"""
// 14j. A release and dump must not move the offer deadline. A second
// death on another disc world must retire the prior return location.
func TestXboxLifeTransitions(t *testing.T) {
    r:=newRezRig(t)
    r.wall()
    offers:=r.prompts()
    r.die(r.b,r.sb,0)
    if !r.cast(r.sa,revive(),rezB,5*time.Second)||len(*offers)!=1 { t.Fatal("no offer") }
    until:=r.b.RezReturn.Until
    if until.Sub(r.b.RezReturn.At)!=120*time.Second { t.Fatal("unexpected timeout") }
    r.respawn(PlayerRespawnDelay)
    r.w.RezOfferDumped(r.sb,r.at(PlayerRespawnDelay))
    debt:=r.b.Debt
    if len(*offers)!=2 || r.b.RezReturn.Until!=until { t.Fatal("reissued offer") }
    if _,_,_,_,ok:=r.w.TakeRezReturn(r.sb,true,until);ok||r.b.Debt!=debt { t.Fatal("expired answer") }
    r.b.World=4
    r.b.X,r.b.Y,r.b.Z=308,32,404
    r.die(r.b,r.sb,4*time.Minute)
    if c:=r.b.Rez;!c.Placed||c.World!=4||c.X!=308||c.Y!=32||c.Z!=404 { t.Fatalf("second death %+v",c) }
    if _,_,_,_,ok:=r.w.TakeRezReturn(r.sb,true,r.at(4*time.Minute+time.Second));ok { t.Fatal("reused earlier offer") }
}
"""
source=server/'internal/entity/resurrect_test.go'
test=folder/'resurrect_test.go'
test.write_text(source.read_text(encoding='utf8')+additional,encoding='utf8')
overlay['Replace'][str(source)]=str(test)
# Exclude the unrelated Unix Getrusage benchmark only in this Windows test overlay.
if sys.platform=='win32':
    overlay['Replace'][str(server/'internal/handlers/questmarks_perf_real_test.go')]=''
spec=folder/'check.json'
spec.write_text(json.dumps(overlay))
cases="""XboxLifeTransitions DeathDropsAggroAndIsToldOnce PlayerRespawnsAfterTheDelay ARezTakesItsShareOnlyOnItsYes ADeclinedRezLeavesTheChance ASecondDeathRetiresTheFirst TheChanceIsKeptOverASaveAndLoad ARezOutOfSightSendsItsTargetBack ARezInSightSetsItsTargetBesideItsCaster TheRespawnsDumpShowsTheRezOfferAgain APaladinsSelfRezAsksBackOrStay OnlyTheKillGroupLootsACorpse OneLooterAtATime ADecayedCorpseClosesItsWindows ATakeAfterAnInPlaceTakeIsByKey APartTakeIsResent NeedBeatsGreedAndTheWinnerGetsIt AWonItemWaitsForItsWinner TheMasterLooterHoldsTheCorpse RaidLootIsKeptOverARestart AWindowOpenOnACorpseClosesAtTheResume""".split()
cmd=[go,'test','-overlay='+str(spec),'-mod=readonly','-buildvcs=false','-count=1','-vet=off','-run','^Test('+'|'.join(cases)+')$','-v','./internal/entity','./internal/handlers']
with (folder/'paired.log').open('w',encoding='utf8') as out:
    done=subprocess.run(cmd,cwd=server,env=env,stdout=out,stderr=subprocess.STDOUT)
log=(folder/'paired.log').read_text(encoding='utf8',errors='replace')
if done.returncode:print(log[:900],log[-700:]);done.check_returncode()
miss=[k for k in cases if '--- PASS: Test'+k+' (' not in log]
assert not miss,miss
print(len(cases),'paired world cases passed',folder/'paired.log')
