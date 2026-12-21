"""Verify all current proof pins and freeze only this new bounded component."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;CONTRACT=BASE/'widget_property_lifecycle_contract'
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def main():
 dest=HERE/'handoff.json'
 if dest.exists():raise FileExistsError('The component is already frozen; preserve its handoff.')
 proofs=[CONTRACT/'source_evidence.json',CONTRACT/'verification.json',CONTRACT/'boundary_host/verification.json',HERE/'target/verification.json']
 external={}
 for path in proofs:
  data=json.loads(path.read_text())
  if 'status'in data:assert data['status']in('passed','compiled'),(path,data['status'])
  for name,digest in data['source_pins'].items():
   assert sha(name)==digest,('Stale proof',path,name);external[str(Path(name).resolve())]=digest
 source=json.loads((CONTRACT/'verification.json').read_text());boundary=json.loads((CONTRACT/'boundary_host/verification.json').read_text());target=json.loads((HERE/'target/verification.json').read_text())
 assert source['cases']==364 and source['original_instructions']==83113 and source['compared_bytes']==6080256 and source['alignment_rejections']==2
 assert boundary['result']==dict(cases=94,checks=693,failures=0)
 assert target['machine']=='I386'and target['emulator_executed']is False
 files={}
 for folder in(HERE,CONTRACT):
  for p in sorted(folder.rglob('*')):
   if p.is_file()and'__pycache__'not in p.parts and p.name!='handoff.json':files[str(p)]=sha(p)
 for name in files:external.pop(name,None)
 report=dict(schema=1,status='frozen',files=files,external_frozen_files=external,source_proof=str(CONTRACT/'verification.json'),boundary_proof=str(CONTRACT/'boundary_host/verification.json'),target_proof=str(HERE/'target/verification.json'),counts=dict(source_cases=source['cases'],original_instructions=source['original_instructions'],compared_bytes=source['compared_bytes'],boundary_cases=boundary['result']['cases'],boundary_checks=boundary['result']['checks']),object_sha256=target['object_sha256'],object_bytes=target['object_bytes'],maximum_static_frame_bytes=target['maximum_static_frame_bytes'],undefined_symbols=target['undefined_symbols'],emulator_executed=False,scope='Original Core/Primitive property comparison, source-ordered writes and live virtual dispatch. Actual virtual geometry/layout methods are caller-owned services. No frozen frontend was edited and no runtime integration or framebuffer parity is claimed.')
 dest.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='frozen',files=len(files),external_files=len(external),handoff_sha256=sha(dest))))
if __name__=='__main__':main()
