"""Run selected community world tests offline, with no player server or save."""
from pathlib import Path
import json,sys,subprocess
q=Path(__file__).resolve().parent
sys.path.insert(0,str(q.parent/'server'))
from build_world import tools, LOCAL
cases="""CastBeginsLandsAndLocksOut CastLockoutEnds CastDuringACastIsNotAnswered CastRefusalsAreSandstorms CastStartSpacing
CastIntoItsRecoveryIsAnswered CastDeathClears CastSpacingAfterInstantLanding CastSelfScope AReplacedLockoutEndsSilently
PlayerRunSpeedIsSandstorms MovementRate CastSpeed CastGate CastTickWithoutDuration RecoveryLeftWords
ALevelGainedGivesItsTrainingPoints ADingFillsHitPointsAndPower AllClassAdvancement14g RealClassQuestRewardsScribe
CreateCharacterAtTheServersLevel StartingAbilities AReplacingLoginKeepsTheLevelReached
MercNativeMenu MercMenuStatsPage MercStartingSetForearms MercGiveEquipTakeBack MercMenu MercMenuItems MercMenuPet
DismissMercenaryFromTheMenu MercEquipGatesAndSlots MercItemsComeBack MercLoginBringsEveryHire MercSameClassUpToThree
TheGroomerPicker TheDyePickerOffer TheDyerPicker TheArmorDyer TheDyerDyesTheTrim DyesAtLoginAndByCommand
DyeCommandCape DyerAnswersByTheRoom LFGWindowsOwnRangeTakesEveryLevel""".split()
go,env=tools(offline=True)
# The upstream performance benchmark uses Unix-only getrusage. Omit just
# that _test.go file with a temporary Go overlay when targeting Windows.
import tempfile
work=tempfile.TemporaryDirectory(dir=q/'runs')
overlay=Path(work.name)/'overlay.json'
other=LOCAL/'eqoa-server/internal/handlers/questmarks_perf_real_test.go'
mapping={str(other.resolve()):''} if sys.platform=='win32' else {}
mapping[str((other.parent.parent/'entity/level14g_test.go').resolve())]=str(q/'level14g.go')
overlay.write_text(json.dumps({'Replace':mapping}))
# Only the clean, exported template. The real-class test copies it before use.
seed=q/'runs'/sys.argv[1]/'Frontiers-Host/initial.db'
assert seed.is_file() and seed.resolve().is_relative_to(q/'runs')
env['EQOA_REAL_DB']=str(seed)
result=subprocess.run([go,'test','-overlay='+str(overlay),'-json','-vet=off','-mod=readonly','-count=1','-run','^Test('+'|'.join(cases)+')$',
    './internal/entity','./internal/database','./internal/handlers'],env=env,cwd=LOCAL/'eqoa-server',stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
work.cleanup()
passed={}
skipped=set()
for line in result.stdout.decode('utf-8','replace').splitlines():
    try:event=json.loads(line)
    except ValueError:
        print(line[:180])
        continue
    name=event.get('Test','')
    if '--- FAIL' in event.get('Output','') or 'level14g_test.go:' in event.get('Output','') or 'classquest_rewards_real_test.go:' in event.get('Output',''):print(event['Output'][:250])
    if event.get('Action')=='skip' and name.startswith('Test'):skipped.add(name[4:])
    if name.startswith('Test') and name[4:] in cases and event.get('Action')=='pass':passed[name[4:]]=event['Package'].split('/')[-1]
    elif event.get('Action')=='fail' or 'FAIL' in event.get('Output','') or event.get('Action')=='build-output':
        print(event.get('Output',name).strip()[:150])
missing=set(cases)-passed.keys()
# The exported database omits the source tools' authoring logs. Track the
# single upstream skip explicitly, then audit runtime rows in starts14g.
logs_absent=b'neither tool has filled this database' in result.stdout
if logs_absent and 'RealClassQuestRewardsScribe' in skipped:
    missing.discard('RealClassQuestRewardsScribe')
    print('SKIP RealClassQuestRewardsScribe (no authoring logs). Run starts14g.py for actual starter rewards.')
print('Passed',len(passed),'skipped',sorted(skipped),'unexpected gaps',sorted(missing))
if result.returncode or missing:raise SystemExit(1)
out=q/'reference14g'
out.mkdir(exist_ok=True)
(out/'world.json').write_text(json.dumps(passed,sort_keys=True,indent=2)+'\n',encoding='utf-8')
