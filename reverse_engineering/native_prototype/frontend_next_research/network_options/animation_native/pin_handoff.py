"""Create a one-time hash handoff after all scheduler evidence is complete."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    destination=HERE/'handoff.json'
    if destination.exists():raise RuntimeError('Frozen handoff already exists')
    host=json.loads((HERE/'verification.json').read_text())
    target=json.loads((HERE/'target/verification.json').read_text())
    source=json.loads((HERE.parent/'animation_contract/verification.json').read_text())
    assert host['status']==source['status']=='passed' and target['status']=='compiled'
    assert host['frozen_oracle_unchanged'] and not target['target_executed']
    for path,digest in host['source_pins'].items():assert sha(Path(path))==digest
    for path,digest in target['source_pins'].items():assert sha(HERE.parents[3]/path)==digest
    roots=[HERE,HERE.parent/'animation_contract']
    files={str(p):sha(p) for root in roots for p in sorted(root.rglob('*'))
           if p.is_file() and '__pycache__' not in p.parts}
    output=dict(status='frozen_for_target_diagnostic',files=files,
        scope='Source-executed scheduler and native host/object proof; no target execution claim.')
    destination.write_text(json.dumps(output,indent=2)+'\n')
    print(json.dumps(dict(files=len(files),handoff_sha256=sha(destination)),indent=2))
if __name__=='__main__':main()
