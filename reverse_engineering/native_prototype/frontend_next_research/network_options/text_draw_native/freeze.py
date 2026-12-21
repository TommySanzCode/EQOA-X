"""Verify completed evidence and preserve this source-backed component."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;ROOT=HERE.parents[3]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    output=HERE/'handoff.json';assert not output.exists(),'Never replace a frozen handoff'
    prior=BASE/'text_layout_native/handoff.json';previous=json.loads(prior.read_text())
    for p,h in previous['pins'].items():assert sha(BASE/p)==h,('Frozen dependency changed',p)
    reports={}
    for name in('host/verification.json','label_host/verification.json','boundary_host/verification.json','pipeline_verification.json'):
        report=json.loads((HERE/name).read_text());assert report['status']=='passed'
        for p,h in report['source_pins'].items():assert sha(p)==h,('Changed since verification',p)
        reports[name]=report
    source=BASE/'text_draw_contract';proof=json.loads((source/'source_evidence.json').read_text())
    assert sha(ROOT/'extracted/NTGUI2.ELF')==proof['original_elf_sha256']
    for p,h in proof['exports'].items():assert sha(source/p)==h
    assert json.loads((source/'verification.json').read_text())['status']=='passed'
    target=json.loads((HERE/'target/verification.json').read_text());assert target['status']=='compiled'
    for p,h in target['source_pins'].items():assert sha(ROOT/p)==h
    for obj in target['objects']:assert sha(HERE/('target/'+obj['name']+'.obj'))==obj['sha256']
    pins=dict(previous['pins']);pins[str(prior.relative_to(BASE))]=sha(prior)
    for folder in(source,HERE):
        for p in folder.rglob('*'):
            if p.is_file()and not any(part in('__pycache__','cache','settings','ghidra_project')for part in p.parts)and p!=output:pins[str(p.relative_to(BASE))]=sha(p)
    report=dict(status='frozen',pins=pins,native_verification=reports,target_verification=target,
        review='Independent read-only review found no source mismatch within the declared pre-draw/shared-cache domain; direct alias and malformed-font regressions added in response. Label request ordering and composition additionally compared with original words.',
        target_executed=False,runtime_integrated=False,scope='Borrowed pre-draw slices, shared measurement/draw cache and ordered label requests. Full glyph rendering, packet allocator and final fractional font cursor remain explicit external owner boundaries. Future corrections require a new version.')
    output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='frozen',files=len(pins),handoff_sha256=sha(output))))
if __name__=='__main__':main()
