"""Create a separate FRT4 work tree from the sealed FRT3 hardware candidate."""
from pathlib import Path
import hashlib,json,shutil
NATIVE=Path(__file__).resolve().parent
OLD=NATIVE/'frontend_iteration3';NEW=NATIVE/'frontend_iteration4'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
checkpoint=json.loads((OLD/'hardware_candidate_checkpoint.json').read_text())
for name,digest in checkpoint['source_pins'].items():assert sha(OLD/name)==digest,name
assert sha(OLD/'xbox/bin/default.xbe')==checkpoint['xbe']['sha256']
assert not NEW.exists(),'Refusing existing iteration'
NEW.mkdir();copied=[]
skip={'objects','bin','host','host_test','decoder_host','decoder_target','playback_host','review_work','previews','target','__pycache__','.git'}
allow={'.c','.cpp','.h','.hpp','.py','.sh','.json','.md','.tsv','.csv','.inc','.txt','.bin','.GPLv3','.ac','.am','.in','.s','.S'}
for directory in ('native','assets','xbox','tests','movie_source','audio_source','gs_source','storage_source','startup_source','startup_assets','controller_source','transition_source','performance'):
    for p in sorted((OLD/directory).rglob('*')):
        relative=p.relative_to(OLD)
        if not p.is_file() or any(part in skip or part.endswith('_host') for part in relative.parts):continue
        if p.suffix not in allow and p.name not in ('COPYING','AUTHORS','README','COPYING.GPL-3.0'):continue
        if relative.parts[0]=='xbox' and len(relative.parts)==2 and p.suffix in ('.json','.tsv'):continue
        target=NEW/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,target)
        copied.append({'path':relative.as_posix(),'sha256':sha(target)})
for name in ('test_runtime.py','runtime_test.cpp'):
    shutil.copyfile(OLD/name,NEW/name);copied.append({'path':name,'sha256':sha(NEW/name)})
report={'predecessor_checkpoint':sha(OLD/'hardware_candidate_checkpoint.json'),'predecessor_xbe':checkpoint['xbe'],
        'copied_files':copied,'user_report':'FRT3 no longer crashes after I Accept, but both menus and intro movie remain laggy. EQOA_RUN.TXT was not found in the Xbox files. No new hardware log supplied.'}
(NEW/'baseline.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'directory':str(NEW),'copied_files':len(copied),'predecessor_unchanged':all(sha(OLD/n)==d for n,d in checkpoint['source_pins'].items())}))
