"""Run selected community world tests offline, with no player server or save."""
from pathlib import Path
import json,sys,subprocess
q=Path(__file__).resolve().parent
sys.path.insert(0,str(q.parent/'server'))
from build_world import tools, LOCAL
cases="""CastBeginsLandsAndLocksOut CastLockoutEnds CastDuringACastIsNotAnswered
CastIntoItsRecoveryIsAnswered CastDeathClears CastSpacingAfterInstantLanding CastSelfScope
ATemplatesSpellIsResisted ATemplatesUnresistableSpell ElementalResistsAcrossClasses
BankFullIsSaid BankStackRoom CraftCreateNeedsRoom CraftCreateMakesTheProduct
CraftCreateFailureTakesWhatAFailureLoses CraftSkillPoints CraftXPRollsRanksAndLevels
MercNativeMenu MercMenuStatsPage MercStartingSetForearms MercGiveEquipTakeBack
MercEquipGatesAndSlots MercItemsComeBack MercLoginBringsEveryHire MercSameClassUpToThree
HandleBuffWindowAndRemove TheBuffWindowCarriesMoreThanEight DyesAtLoginAndByCommand
DyeCommandCape DyerAnswersByTheRoom CrashReportFiledAsAPetition BugNoteGoesWithTheNextPetition
PetitionRefusals CreateCharacterAtTheServersLevel StartingAbilities""".split()
go,env=tools(offline=True)
# The upstream performance benchmark uses Unix-only getrusage. Omit just
# that _test.go file with a temporary Go overlay when targeting Windows.
import tempfile
work=tempfile.TemporaryDirectory(dir=q/'runs')
overlay=Path(work.name)/'overlay.json'
other=LOCAL/'eqoa-server/internal/handlers/questmarks_perf_real_test.go'
overlay.write_text(json.dumps({'Replace':{str(other.resolve()):''} if sys.platform=='win32' else {}}))
result=subprocess.run([go,'test','-overlay='+str(overlay),'-json','-vet=off','-mod=readonly','-count=1','-run','^Test('+'|'.join(cases)+')$',
    './internal/entity','./internal/database','./internal/handlers'],env=env,cwd=LOCAL/'eqoa-server',stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
work.cleanup()
passed={}
for line in result.stdout.decode('utf-8','replace').splitlines():
    try:event=json.loads(line)
    except ValueError:
        print(line[:180])
        continue
    name=event.get('Test','')
    if name.startswith('Test') and name[4:] in cases and event.get('Action')=='pass':passed[name[4:]]=event['Package'].split('/')[-1]
    elif event.get('Action')=='fail' or 'FAIL' in event.get('Output','') or event.get('Action')=='build-output':
        print(event.get('Output',name).strip()[:150])
missing=set(cases)-passed.keys()
print('Passed',len(passed),'not passed',sorted(missing))
if result.returncode or missing:raise SystemExit(1)
out=q/'reference14f'
out.mkdir(exist_ok=True)
(out/'world.json').write_text(json.dumps(passed,sort_keys=True,indent=2)+'\n',encoding='utf-8')
