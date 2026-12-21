"""Record this reviewed menu version after the shared host tests and visual review."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
MENU=HERE.parent
ROOT=MENU.parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    host=json.loads((MENU/'host_validation.json').read_text(encoding='utf-8'))
    assert host['result'].startswith('PASS:') and len(host['frames'])==9
    paths={MENU/name for name in host['source_sha256']}
    for name,digest in host['source_sha256'].items():assert sha(MENU/name)==digest,name
    for frame in host['frames']:assert sha(MENU/frame['path'])==frame['sha256'],frame['path']
    assets=json.loads((MENU/'assets/packed_assets.json').read_text(encoding='utf-8'))
    assert not assets['ps2_prompt_atlas_in_runtime'] and assets['source_textures_unmodified']
    for asset in assets['inputs']+[assets['output']]:
        path=ROOT/asset['path'];assert sha(path)==asset['sha256'],str(path);paths.add(path)
    paths.update(MENU/name for name in ('host_validation.json','assets/packed_assets.json','pack_assets.py','build_host.py',
        'xbox/host_test/verification.json','xbox/pin_reviewed_inputs.py'))
    report={'build_id':'MENU1-20260911-A','host_tests_and_source_review_complete':True,
        'review_scope':'Root completed shared menu core tests, nine guarded host frames and visual QA; source agent reviewed controller/display path; platform host checks cover input repeat and visible-state cache.',
        'inputs':{str(path.relative_to(MENU)):sha(path) for path in sorted(paths)},'target_executed':False}
    (HERE/'pins.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'pinned_files':len(paths),'build_id':report['build_id']}))
if __name__=='__main__':main()
