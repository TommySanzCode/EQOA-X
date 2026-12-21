"""Pin the finished hardware candidate and its evidence; no source mutation."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
build=json.loads((HERE/'xbox/build_report.json').read_text())
package=json.loads((HERE/'hardware_package.json').read_text())
assert build['status']=='linked' and build['sources_unchanged_during_build']
for name,digest in build['source_pins'].items():assert sha(HERE/name)==digest,name
assert sha(HERE/'xbox/bin/default.xbe')==build['xbe']['sha256']
for key in ('archive','source_archive'):
    p=Path(package[key]['path']);assert p.stat().st_size==package[key]['bytes'] and sha(p)==package[key]['sha256']
for r in package['files']:
    p=Path(package['game_directory'])/r['path'];assert p.stat().st_size==r['bytes'] and sha(p)==r['sha256']
evidence=[]
for p in HERE.rglob('*.json'):
    if p.name in ('verification.json','source_evidence.json','source.json','manifest.json','build_report.json','image_inspection.json','hardware_package.json') or p.name.endswith('_checks.json'):
        evidence.append({'path':p.relative_to(HERE).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)})
for name in ('README.md','HANDOFF_CURRENT.md','movie_source/DECODER_PATH.md','review_work/memory_audit/MEMORY_AUDIT.md'):
    p=HERE/name;evidence.append({'path':name,'bytes':p.stat().st_size,'sha256':sha(p)})
report={'build_id':build['build_id'],'source_pins':build['source_pins'],'xbe':build['xbe'],
        'packages':{k:package[k] for k in ('archive','source_archive')},'evidence':sorted(evidence,key=lambda r:r['path']),
        'preserved_predecessor_files':build['preserved_file_count'],'sdk_archives':build['sdk_archives'],
        'release_files_immutable':True,'working_tree_may_continue_in_new_identified_build':True,
        'xbox_execution_observed':False,'ps2_equivalence_established':False,'next_validation':'Original Xbox run and EQOA_RUN.TXT from this exact XBE'}
out=HERE/'hardware_candidate_checkpoint.json'
out.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'checkpoint':str(out),'sha256':sha(out),'evidence_files':len(evidence),'source_files':len(build['source_pins']),'xbe':build['xbe']},indent=2))
