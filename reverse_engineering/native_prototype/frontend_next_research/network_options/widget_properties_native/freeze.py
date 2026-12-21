from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;ROOT=HERE.parents[3]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    output=HERE/'handoff.json';assert not output.exists()
    prior=BASE/'scene_construction_native/handoff.json';previous=json.loads(prior.read_text());pins=dict(previous['pins'])
    for p,h in pins.items():assert sha(BASE/p)==h,('Frozen dependency changed',p)
    pins[str(prior.relative_to(BASE))]=sha(prior)
    reports={}
    for name in('host/verification.json','boundary_verification.json'):
        r=json.loads((HERE/name).read_text());assert r['status']=='passed'
        for p,h in r['source_pins'].items():assert sha(p)==h
        reports[name]=r
    source=BASE/'widget_factory_contract';proof=json.loads((source/'source_evidence.json').read_text())
    assert sha(ROOT/'extracted/NTGUI2.ELF')==proof['original_elf_sha256']
    for p,h in proof['exports'].items():assert sha(source/p)==h
    meta=json.loads((source/'metadata.json').read_text());assert sha(HERE/'metadata.inc')==meta['metadata_sha256']and sha(source/'generate_metadata.py')==meta['generator_sha256']
    assert json.loads((source/'callback_boundary.json').read_text())['status']=='passed'
    target=json.loads((HERE/'target/verification.json').read_text());assert target['status']=='compiled'
    for p,h in target['source_pins'].items():assert sha(ROOT/p)==h
    assert sha(HERE/'target/properties.obj')==target['object_sha256']
    for folder in(HERE,source):
        for p in folder.rglob('*'):
            if p.is_file()and p!=output and not any(part in('__pycache__','cache','settings')for part in p.parts):pins[str(p.relative_to(BASE))]=sha(p)
    report=dict(status='frozen',pins=pins,reports=reports,target=target,target_executed=False,runtime_integrated=False,
        review='Independent read-only review found no supported-domain ownership or ordering defect. Two-phase validation, complete object/input/metadata overlap rejection and bounded immutable ancestry checked.',
        scope='Class-only or ancestor-first defaults/property setters over borrowed original-sized object images. Nonzero allocating callback-list setters and complete factory lifecycle hooks remain external; no XBE or PS2 parity claim.')
    output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='frozen',files=len(pins),handoff_sha256=sha(output))))
if __name__=='__main__':main()
