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
if(HERE/'handoff.json').exists():raise FileExistsError('Root checkpoint already frozen')
original={};summary={}
for path in(HERE/'host/verification.json',HERE/'host_root/verification.json',HERE/'host_root/boundaries_verification.json',HERE/'packet_verification.json',HERE/'target/verification.json'):
 report=json.loads(path.read_text());assert report['status']in('passed','compiled')
 pins=report.get('inputs',report.get('source_pins',{}))
 for name,digest in pins.items():
  assert sha(name)==digest,name
  if not Path(name).resolve().is_relative_to(HERE):original[name]=digest
 summary[str(path.relative_to(HERE))]={k:v for k,v in report.items()if k not in('inputs','source_pins','source_words','fixtures')}
# Preserve the frozen component provenance, including original instruction
# listings and interpreter dependencies, without duplicating prior raw fixtures.
for folder in('factory_lifecycle_native','widget_properties_native','widget_packets_native','live_geometry_native'):
 p=BASE/folder/'handoff.json';original[str(p)]=sha(p);report=json.loads(p.read_text())
 for group in('files','pins','original_inputs'):
  for name,digest in report.get(group,{}).items():
   p=Path(name);p=p if p.is_absolute()else BASE/p
   if p.suffix.lower()in('.py','.hpp','.cpp','.inc','.tsv','.elf'):
    assert sha(p)==digest,name;original[str(p)]=digest
files=[p for p in HERE.rglob('*')if p.is_file()and p.name!='handoff.json'and not any(v in('cache','settings','__pycache__')for v in p.relative_to(HERE).parts)and 'failure'not in p.name]
result=dict(status='original_source_validated_target_compiled',component='root_class_native',pins={str(p):sha(p)for p in files},original_inputs=original,validation=summary,emulator_executed=False,scope='Original ApplicationShell factory/lifecycle and executed service seams; no drawing or full settings scene.')
verify(result);(HERE/'handoff.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(status=result['status'],files=len(files),original_inputs=len(original))))
