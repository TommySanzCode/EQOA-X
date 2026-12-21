"""Seal verified producer evidence; preserve all previous frozen components."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 pins={}
 for name in ('verification.json','boundaries_verification.json','target/verification.json'):
  p=HERE/name;r=json.loads(p.read_text())
  if r['status'] not in ('passed','compiled'):raise ValueError('Incomplete validation')
  for key in ('inputs','sdk_libraries'):pins.update(r.get(key,{}))
  pins[str(p)]=sha(p)
 for folder in ('cursor_routing_contract','widget_hierarchy_native'):
  p=BASE/folder/'handoff.json';pins.update(json.loads(p.read_text())['files']);pins[str(p)]=sha(p)
 for folder in (HERE,BASE/'root_pointer_contract'):
  for p in folder.rglob('*'):
   if p.is_file() and p.name!='handoff.json' and '__pycache__' not in p.parts:
    key=str(p);digest=sha(p)
    if key in pins and pins[key]!=digest:raise ValueError('Validation input changed: '+key)
    pins[key]=digest
 for p,h in pins.items():
  if sha(p)!=h:raise ValueError('Frozen input changed: '+p)
 report=dict(status='frozen',files=pins,scope='Complete original root pointer producers; bounded borrowed hierarchy FIFO and twelve root/cache words. No external oracle services. No timer/event-pump integration or emulator execution.')
 p=HERE/'handoff.json'
 if p.exists():raise ValueError('Refuse to overwrite frozen handoff')
 p.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='frozen',files=len(pins),handoff_sha256=sha(p))))
if __name__=='__main__':main()
