"""Seal the verified scalar hooks and their actual frozen dependency closure."""
from pathlib import Path
import hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;CONTRACT=BASE/'widget_hooks_contract'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 out=HERE/'handoff.json'
 if out.exists():raise RuntimeError('Already frozen; corrections require a new version')
 files={}
 def pin(p,value=None):
  p=Path(p).resolve(strict=True);actual=sha(p)
  if value is not None:assert value==actual,('Changed dependency',str(p))
  if str(p)in files:assert files[str(p)]==actual
  files[str(p)]=actual
 path=BASE/'callback_lists_native/handoff.json';data=json.loads(path.read_bytes());assert data['status']=='frozen';pin(path)
 for key in('files','external_frozen_files','dependency_handoffs'):
  for p,v in data.get(key,{}).items():p=Path(p);pin(p if p.is_absolute()else BASE/p,v)
 source=json.loads((CONTRACT/'verification.json').read_bytes());target=json.loads((HERE/'target/verification.json').read_bytes());bounds=json.loads((CONTRACT/'boundary_verification.json').read_bytes())
 assert source['status']==bounds['status']=='passed'and target['status']=='compiled'
 assert sha(CONTRACT/'cases.json')==source['cases_sha256']
 assert sha(HERE/'target/hooks.obj')==target['object_sha256']
 for report in(source,target,bounds):
  for p,v in report['source_pins'].items():pin(p,v)
 for root in(HERE,CONTRACT):
  for p in sorted(root.rglob('*')):
   if p.is_file()and'__pycache__'not in p.parts and p.name!='handoff.json':pin(p)
 report=dict(status='frozen',files=files,source_cases=source['cases'],source_snapshots=source['states'],compared_words=source['compared_words'],compared_bytes=source['compared_bytes'],original_instructions=source['original_instructions'],native_boundary_cases=bounds['cases'],native_boundary_checks=bounds['checks'],object_bytes=target['object_bytes'],object_sha256=target['object_sha256'],maximum_static_frame_bytes=target['maximum_static_frame_bytes'],independent_review='xemu_media identified mutating ownership rejection; root corrected preflight and added nonmutation regressions. See REVIEW.md.',target_executed=False,scope='Original Core/Button pre, Core final and Composite middle scalar hooks. Packet, class-method and callback resources remain explicit services; no full-menu or PS2 pixel parity claim.')
 out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='frozen',files=len(files),handoff_sha256=sha(out),cases=source['cases'],boundary_cases=bounds['cases'])))
if __name__=='__main__':main()
