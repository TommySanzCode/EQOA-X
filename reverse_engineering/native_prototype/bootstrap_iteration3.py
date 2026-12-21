"""Create a separate hardware-fix working tree; preserve the released FRT2."""
from pathlib import Path
import hashlib,json,shutil
NATIVE=Path(__file__).resolve().parent
OLD=NATIVE/'frontend_iteration2'
NEW=NATIVE/'frontend_iteration3'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
checkpoint=json.loads((OLD/'hardware_candidate_checkpoint.json').read_text())
for name,digest in checkpoint['source_pins'].items():assert sha(OLD/name)==digest,name
assert sha(OLD/'xbox/bin/default.xbe')==checkpoint['xbe']['sha256']
assert not NEW.exists(),'New work directory already exists'
NEW.mkdir()
copied=[]
skip={'objects','bin','host','host_test','decoder_host','decoder_target','playback_host','review_work','previews','__pycache__','.git'}
allow={'.c','.cpp','.h','.hpp','.py','.sh','.json','.md','.tsv','.csv','.inc','.txt','.bin','.GPLv3','.ac','.am','.in','.s','.S'}
for name in ('native','assets','xbox','tests','movie_source','audio_source','gs_source','storage_source','startup_source','startup_assets','controller_source','transition_source'):
    base=OLD/name
    for p in sorted(base.rglob('*')):
        relative=p.relative_to(OLD)
        if not p.is_file() or any(part in skip or part.endswith('_host') for part in relative.parts):continue
        if p.suffix not in allow and p.name not in ('COPYING','AUTHORS','README','COPYING.GPL-3.0'):continue
        # Reports describing the older built image remain evidence in OLD.
        if relative.parts[0]=='xbox' and len(relative.parts)==2 and p.suffix in ('.json','.tsv'):continue
        target=NEW/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,target)
        copied.append({'path':relative.as_posix(),'sha256':sha(target)})
for name in ('test_runtime.py','runtime_test.cpp'):
    shutil.copyfile(OLD/name,NEW/name);copied.append({'path':name,'sha256':sha(NEW/name)})
evidence=NEW/'hardware_evidence';evidence.mkdir()
log=Path.home()/'Desktop'/'EQOA_RUN.TXT'
shutil.copyfile(log,evidence/'FRT2_user_run_20260911.txt')
(NEW/'baseline.json').write_text(json.dumps({'predecessor_checkpoint':sha(OLD/'hardware_candidate_checkpoint.json'),'predecessor_xbe':checkpoint['xbe'],'copied_files':copied,'user_log_sha256':sha(log),'user_report':'Laggy, crashed after selecting I Accept on original Xbox. Last persisted log entry is movie_begin; exact fault location unknown.'},indent=2)+'\n')
print(json.dumps({'directory':str(NEW),'copied_files':len(copied),'user_log_sha256':sha(log),'predecessor_unchanged':all(sha(OLD/n)==d for n,d in checkpoint['source_pins'].items())}))
