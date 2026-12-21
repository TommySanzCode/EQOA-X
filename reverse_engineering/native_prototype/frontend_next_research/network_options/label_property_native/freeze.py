"""Freeze the verified Label property component and borrowed source closure."""
from pathlib import Path
import hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;CONTRACT=BASE/'label_property_contract'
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
 for name in('label_lifecycle_native/handoff.json','label_layout_lifecycle_native/handoff.json'):
  path=BASE/name;data=json.loads(path.read_bytes());assert data['status']=='frozen';pin(path)
  for key in('files','external_frozen_files','dependency_handoffs'):
   for p,v in data.get(key,{}).items():p=Path(p);pin(p if p.is_absolute()else BASE/p,v)
 source=json.loads((CONTRACT/'verification.json').read_bytes());target=json.loads((HERE/'target/verification.json').read_bytes());bounds=json.loads((CONTRACT/'native_boundaries_verification.json').read_bytes())
 assert source['status']==bounds['status']=='passed'and target['status']=='compiled'
 for report in(source,target,bounds):
  for p,v in report['source_pins'].items():pin(p,v)
 for root in(HERE,CONTRACT):
  for p in sorted(root.rglob('*')):
   if p.is_file()and'__pycache__'not in p.parts and p.name!='handoff.json':pin(p)
 report=dict(status='frozen',files=files,source_cases=source['cases'],source_snapshots=source['snapshots'],compared_words=source['compared_words'],compared_bytes=source['compared_bytes'],original_instructions=source['original_instructions'],native_boundary_cases=bounds['cases'],native_boundary_checks=bounds['checks'],object_bytes=target['object_bytes'],object_sha256=target['object_sha256'],maximum_static_frame_bytes=target['maximum_static_frame_bytes'],independent_review='fidelity_next reviewed original ordering/live reads/full64 returns and supplied81 native boundary cases/462 checks; no blocking issue remains within the declared domain. See NATIVE_REVIEW.md.',target_executed=False,scope='Original1547b4 Label runtime string/ellipsis/spacing/color updates, actual duplicate/measure helper paths. Inherited Primitive property update remains a required real service; no framebuffer or complete-scene claim.')
 out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='frozen',files=len(files),handoff_sha256=sha(out),cases=source['cases'],boundary_cases=bounds['cases'])))
if __name__=='__main__':main()
