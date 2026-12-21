"""Pin this bounded review's final source, proof and compile-only artifacts."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
host=json.loads((HERE/'audio_active_host/results.json').read_text())
code=json.loads((HERE/'audio_active_i386/results.json').read_text())
for relative,expected in host['input_sha256'].items():assert sha(BASE.parent/relative)==expected,relative
for relative,expected in code['sources'].items():assert sha(BASE.parent/relative)==expected,relative
paths=[BASE/'native/ui_audio.cpp',BASE/'native/ui_audio.hpp']
paths += sorted(p for p in HERE.glob('audio_active*') if p.is_file())
paths += sorted(p for folder in ['audio_active_host','audio_active_i386'] for p in (HERE/folder).iterdir() if p.is_file())
paths=[p for p in paths if p.name!='audio_active_manifest.json']
result={'status':'passed','files':{p.relative_to(BASE).as_posix():{'bytes':p.stat().st_size,'sha256':sha(p)} for p in paths},
        'target_execution':False,'sealed_FRT3_unchanged':True}
(HERE/'audio_active_manifest.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'status':'passed','files':len(paths),'ui_audio_cpp_sha256':sha(BASE/'native/ui_audio.cpp'),'ui_audio_hpp_sha256':sha(BASE/'native/ui_audio.hpp')}))
