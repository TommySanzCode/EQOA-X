"""Seal or read-only verify the terrain retry milestone and prior preserved work."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
MANIFEST=ROOT/'TERRAIN_RETRY_CHECKPOINT.json'
PREVIOUS='40792a8045301b7b30d204cf672a84da4a5e8167466abf71bf7737139185033d'
SCREENSHOTS='c793323d808e4386c0f99d9d23d2efa1b7c936de44234ef524c1095b7535ff3e'
PROJECTS=('terrain_retry','terrain_retry_xbox')

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def row(p,base):return dict(path=p.relative_to(base).as_posix(),bytes=p.stat().st_size,sha256=sha(p))
def check(base,r):
    p=base/r['path'];assert p.stat().st_size==r['bytes'] and sha(p)==r['sha256'],str(p)
def inner(p):
    data=read(p);assert len(data['files'])==data['file_count']
    assert sum(r['bytes'] for r in data['files'])==data['total_bytes']
    for r in data['files']:check(p.parent,r)
    return data
def run(script):
    p=subprocess.run([sys.executable,'-B',str(script)],capture_output=True,text=True,timeout=45,
        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    assert p.returncode==0,(script,p.stderr)
    return json.loads(p.stdout)

def verify_evidence():
    host=ROOT/'native_prototype/terrain_retry';target=ROOT/'native_prototype/terrain_retry_xbox'
    audit=read(host/'audit_results.json')
    assert audit['status']=='pass' and audit['mismatches']==0 and audit['excluded_cases']==0
    assert audit['exact_float32_components']==19416
    for name,key in [('audit_terrain_retry.py','script_sha256'),('terrain_retry.hpp','header_sha256'),('bin/terrain_retry.exe','exe_sha256')]:
        assert sha(host/name)==audit[key],name
    source=read(host/'SOURCE_EVIDENCE.json');assert source['mismatches']==0 and source['checked_words']==1550
    assert sha(host/'prove_source.py')==source['script_sha256']
    for name,pin in source['sources_and_preserved_files_sha256'].items():assert sha(ROOT/name)==pin,name
    # Retain and expose the known old prose-file discrepancy; never repair it.
    diff=source['preexisting_checkpoint_differences'];assert len(diff)==1
    assert diff[0]['path']=='native_prototype/sphere_query/SPHERE_SOURCE_REVIEW.md'
    assert sha(ROOT/diff[0]['path'])==diff[0]['current_sha256']
    author=read(host/'verification.json');assert author['status']=='passed' and author['prior_artifacts_unchanged']
    assert author['executable_sha256']==audit['exe_sha256'] and author['header_sha256']==audit['header_sha256']
    fixtures=read(target/'independent_fixtures.json');assert fixtures['status']=='pass' and fixtures['mismatches']==0
    for name,key in [('fixtures.bin','fixtures_sha256'),('fixtures.json','metadata_sha256'),('audit_fixtures.py','script_sha256')]:
        assert sha(target/name)==fixtures[key],name
    assert sha(host/'audit_terrain_retry.py')==fixtures['sequence_auditor_sha256']
    linked=read(target/'independent_target_audit.json');assert linked['status']=='pass' and linked['mismatches']==0
    assert sha(target/'bin/default.xbe')==linked['xbe_sha256'] and sha(target/'audit_target_link.py')==linked['script_sha256']
    review=read(target/'review_fixture_evidence.json')
    assert review['status']=='passed' and review['mismatches']==0 and review['analytical_words']==342
    assert sha(target/'review_fixtures.py')==review['script_sha256']
    for name,pin in review['files'].items():
        p=target/name;assert p.stat().st_size==pin['bytes'] and sha(p)==pin['sha256'],name
    return diff

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--seal',action='store_true');args=parser.parse_args()
    assert sha(ROOT/'SKITTER_CHECKPOINT.json')==PREVIOUS
    prior=run(ROOT/'verify_skitter.py');assert prior['status']=='pass' and prior['manifest_sha256']==PREVIOUS
    evidence_path=ROOT/'native_prototype/runtime_evidence/2026-09-11_skitter_run/checkpoint.json'
    assert sha(evidence_path)==SCREENSHOTS
    screenshots=inner(evidence_path)
    diff=verify_evidence()
    if args.seal:
        assert not MANIFEST.exists(),'Preserve existing seals; create a new milestone.'
        for name in ('terrain_retry/README.md','terrain_retry/SOURCE_REVIEW.md','terrain_retry/INDEPENDENT_AUDIT.md',
            'terrain_retry_xbox/README.md','terrain_retry_xbox/TERRAIN_LINK_REVIEW.md',
            'terrain_retry_xbox/INDEPENDENT_FIXTURE_AUDIT.md','terrain_retry_xbox/INDEPENDENT_TARGET_AUDIT.md'):
            assert (ROOT/'native_prototype'/name).is_file(),name
        milestones=[]
        for name in PROJECTS:
            base=ROOT/'native_prototype'/name;manifest=base/'checkpoint.json'
            assert not manifest.exists(),str(manifest)
            files=[row(p,base) for p in sorted(base.rglob('*')) if p.is_file() and '__pycache__' not in p.parts]
            manifest.write_text(json.dumps(dict(scope=name+' static-room collision retry diagnostic',
                file_count=len(files),total_bytes=sum(r['bytes'] for r in files),files=files,
                original_execution=False,new_xbox_execution=False),indent=2)+'\n',encoding='utf-8')
            milestones.append(row(manifest,ROOT))
        current=dict(scope='Terrain query / Skitter / query bridge and new Xbox diagnostic',
            previous_manifest_sha256=PREVIOUS,skitter_screenshot_manifest_sha256=SCREENSHOTS,
            milestones=milestones,files=[row(ROOT/name,ROOT) for name in
                ('TERRAIN_RETRY_REPORT.md','verify_terrain_retry.py','prepare_terrain_audit.py')],
            preexisting_nested_checkpoint_differences=diff,original_execution=False,new_xbox_execution=False)
        MANIFEST.write_text(json.dumps(current,indent=2)+'\n',encoding='utf-8')
    current=read(MANIFEST)
    assert current['previous_manifest_sha256']==PREVIOUS and current['skitter_screenshot_manifest_sha256']==SCREENSHOTS
    count=total=0
    for r in current['milestones']:
        check(ROOT,r);d=inner(ROOT/r['path']);count+=d['file_count']+1;total+=d['total_bytes']+r['bytes']
    for r in current['files']:check(ROOT,r);count+=1;total+=r['bytes']
    print(json.dumps(dict(status='pass',new_files_checked=count,new_bytes_checked=total,
        preserved_skitter_files=prior['new_files_checked'],preserved_walking_files=prior['preserved_walking_files'],
        preserved_continuation_files=prior['preserved_continuation_files'],preserved_morning_files=prior['preserved_morning_files'],
        preserved_camera_evidence_files=prior['preserved_camera_evidence_files'],
        preserved_walking_evidence_files=prior['preserved_walking_evidence_files'],
        preserved_skitter_evidence_files=screenshots['file_count'],mismatches=0,
        separately_recorded_preexisting_prose_discrepancies=len(diff),manifest_sha256=sha(MANIFEST),
        rebuild_or_original_or_target_execution=False)))

if __name__=='__main__':main()
