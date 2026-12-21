"""Pin the final tested/inspected candidate and confirm its predecessor."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    build=json.loads((HERE/'xbox/build_report.json').read_text())
    image=json.loads((HERE/'xbox/image_inspection.json').read_text())
    assert build['status']=='linked' and build['sources_unchanged_during_build']
    assert image['status']=='passed' and image['xbe']==build['xbe']
    assert sha(HERE/'xbox/bin/default.xbe')==build['xbe']['sha256']
    for name,digest in build['source_pins'].items():assert sha(HERE/name)==digest,name
    prior=HERE.parent/'frontend_iteration2'
    baseline=json.loads((HERE/'baseline.json').read_text())
    assert sha(prior/'hardware_candidate_checkpoint.json')==baseline['predecessor_checkpoint']
    sealed=json.loads((prior/'hardware_candidate_checkpoint.json').read_text())
    for name,digest in sealed['source_pins'].items():assert sha(prior/name)==digest,name
    assert sha(prior/'xbox/bin/default.xbe')==baseline['predecessor_xbe']['sha256']
    reports=['host_test/verification.json','tests/runtime_flow_host/verification.json','tests/startup_runtime_host/verification.json',
             'performance/results.json','performance/xbox_codegen.json','performance/audio_host/verification.json',
             'movie_source/allocation_host/verification.json','movie_source/decoder_host/verification.json',
             'movie_source/decoder_host/frt2_comparison.json','movie_source/decoder_host/stream_verification.json',
             'movie_source/playback_host/verification.json','xbox/tests/movie_binding_host/verification.json',
             'xbox/tests/run_log_host/verification.json','xbox/tests/audio_output_checks.json',
             'xbox/build_report.json','xbox/image_inspection.json','xbox/dependencies.json','hardware_package.json',
             'xbox/tests/audio_lifecycle/AUDIO_LIFECYCLE.md','xbox/tests/audio_lifecycle/backend_evidence.json','xbox/STARTUP_CHECKPOINTS.md',
             'README.md','HARDWARE_FIX.md','HANDOFF_CURRENT.md','review_work/AUDIO_LIFECYCLE_REVIEW.md',
             'review_work/audio_lifecycle_review.json','hardware_evidence/FRT2_user_run_20260911.txt']
    evidence={name:sha(HERE/name) for name in reports}
    result={'build_id':build['build_id'],'xbe':build['xbe'],'source_pins':build['source_pins'],'evidence_pins':evidence,
            'predecessor_unchanged':True,'target_executed':False,'full_ps2_equivalence_established':False}
    (HERE/'hardware_candidate_checkpoint.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'build_id':result['build_id'],'sources':len(result['source_pins']),'evidence_files':len(evidence),'xbe':result['xbe'],'predecessor_unchanged':True},indent=2))
if __name__=='__main__':main()
