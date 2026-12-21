from pathlib import Path
import hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def verify(report):
 for group in('pins','original_inputs'):
  for name,digest in report[group].items():assert sha(name)==digest,name
if '--verify'in sys.argv:
 report=json.loads((HERE/'handoff.json').read_text());verify(report);print(json.dumps(dict(status='unchanged',files=len(report['pins']),original_inputs=len(report['original_inputs']))));raise SystemExit
if(HERE/'handoff.json').exists():raise FileExistsError('Scene root prefix already frozen')
original={};summary={}
for path in(HERE/'verification.json',HERE/'order_verification.json',HERE/'scene_verification.json',HERE/'scene_prefix_verification.json',HERE/'target/verification.json'):
 report=json.loads(path.read_text());assert report['status']in('passed','compiled')
 pins=report.get('inputs',report.get('source_pins',{}))
 for name,digest in pins.items():
  assert sha(name)==digest,name
  if not Path(name).resolve().is_relative_to(HERE):original[name]=digest
 summary[str(path.relative_to(HERE))]={k:v for k,v in report.items()if k not in('inputs','source_pins','extra_words','source','fixtures')}
for folder in('scene_runtime_native','root_class_native'):
 p=BASE/folder/'handoff.json';original[str(p)]=sha(p);report=json.loads(p.read_text())
 for group in('original_inputs','pins'):
  for name,digest in report.get(group,{}).items():
   p=Path(name)
   if group=='original_inputs'or p.suffix.lower()in('.py','.hpp','.cpp','.inc','.tsv','.elf'):
    assert sha(p)==digest,name;original[name]=digest
files=[p for p in HERE.rglob('*')if p.is_file()and p.name!='handoff.json'and not any(v in('cache','settings','__pycache__')for v in p.relative_to(HERE).parts)and 'failure'not in p.name]
result=dict(status='source_sequence_prefix_validated_target_compiled',component='scene_root_runtime_native',pins={str(p):sha(p)for p in files},original_inputs=original,validation=summary,emulator_executed=False,completed_source_calls=20,stopped_source_call='0014c93c',public_widgets=9,private_children=4,root_objects=1,scope='Actual retained ApplicationShell plus first original Network Settings construction prefix; no drawing or full scene.')
verify(result);(HERE/'handoff.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(status=result['status'],files=len(files),original_inputs=len(original))))
