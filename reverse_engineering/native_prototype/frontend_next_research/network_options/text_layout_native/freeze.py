"""Validate final evidence and pin this new component without altering dependencies."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;PARENT=HERE.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    output=HERE/'handoff.json'
    if output.exists():raise FileExistsError(output)
    paths=[PARENT/name for name in('text_layout_contract','text_layout_native','font_native','font_recovery','font_geometry','initial_composition_contract','focus_navigation_contract','initial_input_contract')]
    pins={}
    for folder in paths:
        for p in folder.rglob('*'):
            if p.is_file()and not any(part in('__pycache__','cache','settings','ghidra_project')for part in p.parts)and p!=output:
                pins[str(p.relative_to(PARENT))]=sha(p)
    report=json.loads((HERE/'host/verification.json').read_text());assert report['status']=='passed'
    target=json.loads((HERE/'target/verification.json').read_text());assert target['status']=='compiled'
    for path,digest in target['source_pins'].items():assert sha(HERE.parents[3]/path)==digest
    for name in('measurement_verification.json','layout_verification.json'):
        assert json.loads((PARENT/'text_layout_contract'/name).read_text())['status']=='passed'
    ref=json.loads((PARENT/'text_layout_contract/reference.json').read_text());assert sha(PARENT/'text_layout_contract'/ref['path'])==ref['sha256']
    payload=dict(status='frozen',pins=pins,native_verification=report,target_verification=target,
        scope='Source-derived bounded text measurement/layout; no XBE created or executed by this handoff. Dependencies are immutable; future corrections require a new version.')
    output.write_text(json.dumps(payload,indent=2)+'\n');print(json.dumps(dict(status='frozen',files=len(pins),handoff_sha256=sha(output))))
if __name__=='__main__':main()
