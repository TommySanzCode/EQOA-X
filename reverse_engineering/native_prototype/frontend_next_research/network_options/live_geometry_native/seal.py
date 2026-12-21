from pathlib import Path
import hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def verify(report):
 for name,digest in report['pins'].items():assert sha(name)==digest,name
 for name,digest in report['original_inputs'].items():assert sha(name)==digest,name
if '--verify'in sys.argv:
 report=json.loads((HERE/'handoff.json').read_text());verify(report);print(json.dumps(dict(status='unchanged',files=len(report['pins']),original_inputs=len(report['original_inputs']))));raise SystemExit
reports=[HERE/'host/verification.json',HERE/'attachment_verification.json',HERE/'boundary_verification.json',HERE/'target/verification.json']
original={};summary={}
for path in reports:
 r=json.loads(path.read_text());assert r['status']in('passed','compiled')
 for name,digest in r.get('inputs',r.get('source_pins',{})).items():assert sha(name)==digest,name
 summary[path.name if path.parent==HERE else path.parent.name+'/'+path.name]={k:v for k,v in r.items()if k not in('inputs','source_pins','per_function_stack')}
 for name,digest in r.get('inputs',r.get('source_pins',{})).items():
  if not Path(name).resolve().is_relative_to(HERE):original[name]=digest
e=json.loads((HERE/'source_evidence.json').read_text());assert sha(e['elf'])==e['elf_sha256'];original[e['elf']]=e['elf_sha256'];original.update(e['inputs'])
files=[p for p in HERE.rglob('*')if p.is_file()and p.name!='handoff.json'and '__pycache__'not in p.parts and 'failure'not in p.name]
report=dict(status='host_source_validated_target_compiled',component='live_geometry_native',pins={str(p):sha(p)for p in files},original_inputs=original,validation=summary,emulator_executed=False,scope='Live Core setters/root cache/redraw queue and Composite attachment/propagation coordination. Actual native child list insertion. External context/visibility/layout methods are explicit unresolved services, not scene completion.')
verify(report);(HERE/'handoff.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status=report['status'],files=len(files),original_inputs=len(original))))
