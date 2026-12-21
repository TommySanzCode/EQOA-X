"""One-time handoff for the reviewed initial transition and original oracle."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;ROOT=HERE.parents[3]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    output=HERE/'handoff.json'
    if output.exists():raise RuntimeError('Frozen handoff already exists')
    host=json.loads((HERE/'verification.json').read_text());target=json.loads((HERE/'target/verification.json').read_text())
    assert host['status']=='passed' and host['frozen_unchanged'] and target['status']=='compiled'
    for path,digest in host['source_pins'].items():assert sha(path)==digest,(path,'host pin')
    for path,digest in target['source_pins'].items():assert sha(ROOT/path)==digest,(path,'target pin')
    inherited=json.loads((BASE/'animation_native/handoff.json').read_text())
    for path,digest in inherited['files'].items():assert sha(path)==digest,(path,'animation pin')
    files=dict(inherited['files'])
    for root in (HERE,BASE/'initial_transition_contract',BASE/'initial_input_contract',BASE/'initial_screen'):
        for path in sorted(root.rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts:files[str(path)]=sha(path)
    output.write_text(json.dumps(dict(status='frozen_for_target_diagnostic',files=files,
        scope='Bounded initial transition with original-word service fixtures; no complete screen or Xbox execution claim.'),indent=2)+'\n')
    print(json.dumps(dict(files=len(files),handoff_sha256=sha(output)),indent=2))
if __name__=='__main__':main()
