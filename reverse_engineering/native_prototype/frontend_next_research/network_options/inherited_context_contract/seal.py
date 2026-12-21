"""Pin this independent completed artifact without touching older proofs."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 paths=[]
 for p in HERE.rglob('*'):
  if not p.is_file()or p.name=='handoff.json' or any(s in('cache','settings','__pycache__')for s in p.relative_to(HERE).parts):continue
  paths.append(p)
 sources=json.loads((HERE/'source_evidence.json').read_text())
 external={str(Path(p)):sha(Path(p))for p in sources['inputs']if not Path(p).is_relative_to(HERE)}
 report=dict(schema=1,component='original inherited widget context',status='frozen',files={str(p.relative_to(HERE)):sha(p)for p in sorted(paths)},external_inputs=external,
  source_verification=json.loads((HERE/'verification.json').read_text()),native_verification=json.loads((HERE/'native/verification.json').read_text()),target_verification=json.loads((HERE/'native/target/verification.json').read_text()),
  limits='Source callback ordering and native scalar results are distinct proofs. No frontend change, emulator launch or complete widget/PS2 rendering equivalence.')
 (HERE/'handoff.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(files=len(paths),handoff_sha256=sha(HERE/'handoff.json'))))
if __name__=='__main__':main()
