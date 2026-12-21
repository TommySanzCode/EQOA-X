"""Seal reviewed new files plus verified frozen dependency manifests."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 if (HERE/'handoff.json').exists():raise FileExistsError('Already frozen')
 pins={};manifests={}
 for name in ('root_pointer_native','widget_hierarchy_native','callback_lists_native','cursor_routing_contract'):
  path=BASE/name/'handoff.json';value=json.loads(path.read_text());found=value.get('files',value.get('inputs'))
  if not isinstance(found,dict):raise ValueError('Unknown frozen manifest schema: '+name)
  for p,h in found.items():
   if sha(p)!=h:raise ValueError('Frozen dependency changed: '+p)
   pins[p]=h
  pins[str(path)]=sha(path);manifests[name]=sha(path)
 for name in ('verification.json','integration_verification.json','boundaries_verification.json','target/verification.json'):
  report=json.loads((HERE/name).read_text())
  if report['status'] not in ('passed','compiled'):raise ValueError('Required proof failed')
  for p,h in report.get('inputs',report.get('source_pins',{})).items():
   if sha(p)!=h:raise ValueError('Stale proof input: '+p)
 for folder in (HERE,BASE/'root_events_contract'):
  for p in folder.rglob('*'):
   if p.is_file()and '__pycache__'not in p.parts and p.name!='handoff.json':pins[str(p)]=sha(p)
 report=dict(schema=1,status='frozen',files=pins,dependencies=manifests,original_pump=0x14f668,scope='Root pointer production, timer service boundary, live FIFO drain and enter/leave/root dispatch. Hierarchy bridge requires stable current record during nested typed dispatch; callback lists concrete. No emulator run.',maximum_static_frame_bytes=164,source_proofs=['verification.json','integration_verification.json'],boundary_proof='boundaries_verification.json',target_proof='target/verification.json',emulator_executed=False)
 (HERE/'handoff.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='frozen',files=len(pins),handoff_sha256=sha(HERE/'handoff.json'))))
if __name__=='__main__':main()
