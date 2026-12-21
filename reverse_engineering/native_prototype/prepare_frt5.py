"""Create a mutable FRT5 copy while retaining all sealed predecessor bytes."""
import hashlib,json,shutil
from pathlib import Path
here=Path(__file__).resolve().parent
prior=here/'frontend_iteration4';new=here/'frontend_iteration5'
assert not new.exists(), 'Refuse to overwrite an existing development iteration'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
pins={str(p.relative_to(prior)):sha(p) for p in prior.rglob('*') if p.is_file()}
shutil.copytree(prior,new,ignore=shutil.ignore_patterns('__pycache__'))
baseline={'predecessor_checkpoint':sha(prior/'hardware_candidate_checkpoint.json'),
          'predecessor_xbe':{'bytes':(prior/'xbox/bin/default.xbe').stat().st_size,'sha256':sha(prior/'xbox/bin/default.xbe')},
          'copied_files':[{'path':name,'sha256':digest} for name,digest in pins.items()],
          'note':'Copied reports/binaries are inherited FRT4 evidence, not validation of FRT5. Build and test before release.'}
(new/'baseline.json').write_text(json.dumps(baseline,indent=2)+'\n')
for p in [new/'xbox/main.cpp',new/'xbox/movie_xbox.cpp',new/'xbox/build.sh']:
    p.write_text(p.read_text().replace('FRT4','FRT5').replace('ITERATION4','ITERATION5'))
p=new/'xbox/build.py';s=p.read_text().replace('FRT4','FRT5').replace("previous=NATIVE/'frontend_iteration3'","previous=NATIVE/'frontend_iteration4'")
s=s.replace("'EQOA_Frontiers_FRT3_Source.zip'):","'EQOA_Frontiers_FRT3_Source.zip','EQOA_Frontiers_FRT4.zip','EQOA_Frontiers_FRT4_Source.zip'):")
p.write_text(s)
(new/'HANDOFF_CURRENT.md').write_text('FRT5 is an unreleased development copy of FRT4. Inherited reports and binaries describe FRT4 only. Work in progress: source-backed Play gate/readiness and autonomous xemu tests. No FRT5 build or emulator result is claimed yet.\n')
assert pins=={str(p.relative_to(prior)):sha(p) for p in prior.rglob('*') if p.is_file()}
print(json.dumps({'created':str(new),'preserved_FRT4_files':len(pins)}))
