from pathlib import Path
import hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def verify(report):
 for group in ('pins','original_inputs'):
  for name,digest in report[group].items():assert sha(name)==digest,name
if '--verify' in sys.argv:
 report=json.loads((HERE/'handoff.json').read_text());verify(report);print(json.dumps(dict(status='unchanged',files=len(report['pins']),original_inputs=len(report['original_inputs']))));raise SystemExit
if (HERE/'handoff.json').exists():raise FileExistsError('Frozen checkpoint already exists')
original={};summary={}
reports=[HERE/'verification.json',HERE/'context_verification.json',HERE/'visibility_verification.json',HERE/'pane_verification.json',HERE/'target/verification.json']
for path in reports:
 report=json.loads(path.read_text());assert report['status'] in ('passed','compiled')
 pins=report.get('inputs',report.get('source_pins',{}))
 for name,digest in pins.items():
  assert sha(name)==digest,name
  if not Path(name).resolve().is_relative_to(HERE):original[name]=digest
 summary[str(path.relative_to(HERE))]={k:v for k,v in report.items()if k not in ('inputs','source_pins','per_function_stack')}
 # Include actual component private headers/generated tables used in the link.
 for name in pins:
  p=Path(name)
  if p.suffix=='.cpp' and not p.resolve().is_relative_to(HERE):
   for dependency in p.parent.rglob('*'):
    if dependency.is_file() and dependency.suffix in ('.h','.hpp','.inc'):original[str(dependency)]=sha(dependency)
files=[]
for p in HERE.rglob('*'):
 if not p.is_file() or p.name=='handoff.json' or any(part in ('cache','settings','__pycache__')for part in p.relative_to(HERE).parts):continue
 if 'failure' in p.name:continue
 files.append(p)
result=dict(status='original_source_validated_target_compiled',component='scene_runtime_native',pins={str(p):sha(p)for p in files},original_inputs=original,validation=summary,emulator_executed=False,scope='Retained actual seven-class construction and attachment with PF resources; no ApplicationShell, complete scene or rendering.')
verify(result);(HERE/'handoff.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(status=result['status'],files=len(files),original_inputs=len(original))))
