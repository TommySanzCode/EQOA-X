"""Freeze callback resource boundaries only after source/native checks agree."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 pins={}
 for name in ('verification.json','boundaries_verification.json','target/verification.json'):
  p=HERE/name;r=json.loads(p.read_text())
  if r['status'] not in ('passed','compiled'):raise ValueError('Incomplete verification')
  for key in ('inputs','sdk_libraries'):
   for path,digest in r.get(key,{}).items():
    if path in pins and pins[path]!=digest:raise ValueError('Mismatched verification input: '+path)
    pins[path]=digest
  pins[str(p)]=sha(p)
 for folder in (HERE,BASE/'callback_lists_contract'):
  for p in folder.rglob('*'):
   if p.is_file() and p.name!='handoff.json' and '__pycache__' not in p.parts:
    key=str(p);digest=sha(p)
    if key in pins and pins[key]!=digest:raise ValueError('Verified input changed: '+key)
    pins[key]=digest
 for p,h in pins.items():
  if sha(p)!=h:raise ValueError('Pinned dependency changed: '+p)
 p=HERE/'handoff.json'
 if p.exists():raise ValueError('Do not overwrite frozen handoff')
 p.write_text(json.dumps(dict(status='frozen',files=pins,scope='Original callback node/list storage, invocation, and destruction. Allocation/free/registered functions are real external services; finite owned depth/budget boundaries. No emulator execution.'),indent=2)+'\n')
 print(json.dumps(dict(status='frozen',files=len(pins),handoff_sha256=sha(p))))
if __name__=='__main__':main()
