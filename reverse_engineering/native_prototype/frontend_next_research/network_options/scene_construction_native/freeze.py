from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;ROOT=HERE.parents[3]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    output=HERE/'handoff.json';assert not output.exists()
    # This existing transitive handoff pins the composition instruction runner,
    # its exported source bytes and all interpreter dependencies.
    previous_path=BASE/'text_draw_native/handoff.json';previous=json.loads(previous_path.read_text());pins=dict(previous['pins'])
    for p,h in pins.items():assert sha(BASE/p)==h,('Frozen dependency changed',p)
    pins[str(previous_path.relative_to(BASE))]=sha(previous_path)
    reports={}
    for name in('host/verification.json','boundary_host/verification.json'):
        r=json.loads((HERE/name).read_text());assert r['status']=='passed'
        for p,h in r['source_pins'].items():assert sha(p)==h
        reports[name]=r
    target=json.loads((HERE/'target/verification.json').read_text());assert target['status']=='compiled'
    for p,h in target['source_pins'].items():assert sha(ROOT/p)==h
    assert sha(HERE/'target/scene.obj')==target['object_sha256']
    for folder in(HERE,BASE/'scene_construction_contract'):
        for p in folder.rglob('*'):
            if p.is_file()and p!=output and '__pycache__'not in p.parts:pins[str(p.relative_to(BASE))]=sha(p)
    r=dict(status='frozen',pins=pins,reports=reports,target=target,target_executed=False,runtime_integrated=False,
        review='Independent read-only review found no normal-path defect; fixed property batches fit32 entries and service failure/reentry guard suppresses subsequent calls.',
        scope='Ordered initial constructor plus nested wrapper requests; stable input globals and synchronous external factory/dictionary/property services. Not full factory initialization, private children, rendered composition or PS2 equivalence.')
    output.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(dict(status='frozen',files=len(pins),handoff_sha256=sha(output))))
if __name__=='__main__':main()
