"""Seal the tested FRT4 source, evidence and package identities."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
build=json.loads((HERE/'xbox/build_report.json').read_text());image=json.loads((HERE/'xbox/image_inspection.json').read_text())
assert build['status']=='linked' and build['sources_unchanged_during_build'] and image['status']=='passed' and image['xbe']==build['xbe']
assert sha(HERE/'xbox/bin/default.xbe')==build['xbe']['sha256']
for name,digest in build['source_pins'].items():assert sha(HERE/name)==digest,name
previous=HERE.parent/'frontend_iteration3';baseline=json.loads((HERE/'baseline.json').read_text())
assert sha(previous/'hardware_candidate_checkpoint.json')==baseline['predecessor_checkpoint']
sealed=json.loads((previous/'hardware_candidate_checkpoint.json').read_text())
for name,digest in sealed['source_pins'].items():assert sha(previous/name)==digest,name
assert sha(previous/'xbox/bin/default.xbe')==baseline['predecessor_xbe']['sha256']
reports=['README.md','HANDOFF_CURRENT.md','baseline.json','xbox/build_report.json','xbox/image_inspection.json','xbox/dependencies.json',
         'host_test/verification.json','tests/runtime_flow_host/verification.json','tests/startup_runtime_host/verification.json',
         'performance/memory_host/verification.json','performance/memory_target/verification.json','performance/MEMORY_ROUTINES.md',
         'performance/audio_active_host/results.json','performance/audio_active_i386/results.json','performance/audio_active_manifest.json',
         'movie_source/decoder_host/verification.json','movie_source/decoder_host/frt2_comparison.json','movie_source/decoder_host/stream_verification.json',
         'movie_source/playback_host/verification.json','movie_source/frame_csc/host/verification.json','movie_source/frame_csc/i386/verification.json',
         'xbox/tests/run_log_host/verification.json','xbox/tests/log_path_evidence/source_evidence.json','xbox/tests/log_path_evidence/PATHS_AND_LOG.md',
         'xbox/tests/diagnostics_host/verification.json','xbox/tests/presentation_checks.json','xbox/tests/movie_binding_host/verification.json',
         'review_work/SOURCE_AGENT_REVIEW.md','review_work/SOURCE_AGENT_REVIEW.json','hardware_package.json']
evidence={name:sha(HERE/name) for name in reports}
package=json.loads((HERE/'hardware_package.json').read_text())
for field in ('archive','source_archive'):
    p=Path(package[field]['path']);assert sha(p)==package[field]['sha256']
report={'build_id':build['build_id'],'xbe':build['xbe'],'source_pins':build['source_pins'],'evidence_pins':evidence,
        'predecessor_unchanged':True,'target_executed':False,'full_ps2_equivalence_established':False}
(HERE/'hardware_candidate_checkpoint.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'build_id':build['build_id'],'source_files':len(build['source_pins']),'evidence_files':len(evidence),'xbe':build['xbe'],'predecessor_unchanged':True},indent=2))
