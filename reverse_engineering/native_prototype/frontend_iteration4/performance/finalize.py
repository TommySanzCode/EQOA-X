from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;M=HERE.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
result=json.loads((HERE/'results.json').read_text())
for rel,digest in result['inputs'].items():assert sha(M/rel)==digest,rel
files={str(p.relative_to(M)):sha(p) for p in HERE.rglob('*') if p.is_file() and p.name!='manifest.json'}
for rel in ['native/renderer.cpp','native/renderer.hpp','native/renderer_fast.hpp']:files[rel]=sha(M/rel)
(HERE/'manifest.json').write_text(json.dumps({'status':'PASS_HOST_DIFFERENTIAL_AND_I386_COMPILE_ONLY','files':files},indent=2)+'\n')
print(json.dumps({'renderer_cpp':sha(M/'native/renderer.cpp'),'renderer_fast_hpp':sha(M/'native/renderer_fast.hpp'),'manifest':sha(HERE/'manifest.json')}))
