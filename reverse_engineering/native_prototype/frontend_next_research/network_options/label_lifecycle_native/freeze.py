"""Seal verified Label sources and every borrowed frozen dependency."""
from pathlib import Path
import hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;CONTRACT=BASE/'label_lifecycle_contract'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 output=HERE/'handoff.json'
 if output.exists():raise RuntimeError('Already frozen; corrections require a new component version')
 files={}
 def pin(p,value=None):
  p=Path(p).resolve(strict=True);actual=sha(p)
  if value is not None and actual!=value:raise AssertionError(('Changed input',str(p)))
  if str(p)in files and files[str(p)]!=actual:raise AssertionError(str(p))
  files[str(p)]=actual
 manifests=[(BASE/'callback_lists_native/handoff.json','files',BASE),(BASE/'factory_lifecycle_native/handoff.json','files',BASE),(BASE/'text_draw_native/handoff.json','pins',BASE),(BASE/'label_backend_contract/handoff.json','files',BASE/'label_backend_contract')]
 for path,key,root in manifests:
  data=json.loads(path.read_bytes());assert data['status']=='frozen';pin(path)
  for p,v in data[key].items():
   p=Path(p);pin(p if p.is_absolute()else root/p,v)
  for p,v in data.get('external_frozen_files',{}).items():pin(BASE/p,v)
 source=json.loads((CONTRACT/'verification.json').read_bytes());target=json.loads((HERE/'target/verification.json').read_bytes());boundary=json.loads((CONTRACT/'native_boundary_host/verification.json').read_bytes())
 assert source['status']=='passed'and target['status']=='compiled'and boundary['exit_code']==0 and boundary['result']['failures']==0
 for report in(source,target):
  for p,v in report['source_pins'].items():pin(p,v)
 for row in boundary['pins']:pin(row['path'],row['sha256'])
 for root in(HERE,CONTRACT):
  for p in sorted(root.rglob('*')):
   if p.is_file()and '__pycache__'not in p.parts and p.name!='handoff.json':pin(p)
 report=dict(status='frozen',files=files,source_cases=source['cases'],source_snapshots=source['snapshots'],compared_words=source['compared_words'],compared_bytes=source['compared_bytes'],original_instructions=source['original_instructions'],boundary_cases=boundary['result']['cases'],boundary_checks=boundary['result']['checks'],objects=target['objects'],maximum_static_frame_bytes=target['maximum_static_frame_bytes'],independent_review='xemu_media reviewed ordering, allocation freshness, cleanup, alias/wrap guards and measurement ownership; identified defects were fixed, and its95-case/2891-check suite passed against final source.',target_executed=False,scope='Concrete original Label pre/middle/ellipsis/destruction hooks with real PF metadata and shared measurement adapter; inherited widget phases, later layout/property callbacks, enclosing resource lifetime and screen rendering remain separate.')
 output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='frozen',files=len(files),handoff_sha256=sha(output),source_cases=source['cases'],boundary_cases=boundary['result']['cases'])))
if __name__=='__main__':main()
