from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
files=['xbox/fast_memory.c','xbox/diagnostics.cpp','xbox/diagnostics.hpp',
 'xbox/game_paths.cpp','xbox/game_paths.hpp','xbox/run_log.cpp','xbox/run_log.hpp',
 'native/ui_audio.cpp','native/ui_audio.hpp','native/ui_music.cpp',
 'performance/memory_host/verification.json','performance/memory_target/verification.json',
 'performance/memory_target/_memcpy.txt','performance/memory_target/_memset.txt',
 'performance/audio_active_host/results.json','performance/audio_active_i386/results.json',
 'xbox/tests/run_log_host/verification.json','xbox/tests/log_path_evidence/source_evidence.json']
memory=json.loads((BASE/files[11]).read_text())
audio=json.loads((BASE/'performance/audio_active_host/results.json').read_text())
assert memory['status']=='passed' and audio['status']=='passed'
assert memory['source_sha256']==hashlib.sha256((BASE/'xbox/fast_memory.c').read_bytes()).hexdigest()
for p in ['native/ui_audio.cpp','native/ui_audio.hpp','native/ui_music.cpp']:
 assert audio['input_sha256']['frontend_iteration4\\'+p.replace('/','\\')]==hashlib.sha256((BASE/p).read_bytes()).hexdigest()
out={'status':'review complete; no actionable correction identified','target_execution':False,
 'reviewer_scope':'Independent source and saved artifact review; authored tests run by their owners, path/logger tests run by this reviewer.',
 'reviewed_xbe':memory['xbe'],
 'files':{p:hashlib.sha256((BASE/p).read_bytes()).hexdigest() for p in files}}
(HERE/'SOURCE_AGENT_REVIEW.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({'status':out['status'],'pinned_files':len(files)}))
