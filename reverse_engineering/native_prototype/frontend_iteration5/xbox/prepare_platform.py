"""Read-only reuse of the previously reviewed direct-XID adapter."""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
BASE=HERE.parent.parent/'frontend_runtime/xbox'
records={}
for name in ('platform_input.hpp','xbox_pad.hpp','xbox_pad.cpp'):
    data=(BASE/name).read_bytes();target=HERE/name
    if target.exists():assert target.read_bytes()==data,name
    else:target.write_bytes(data)
    records[name]={'source':str(BASE/name),'sha256':hashlib.sha256(data).hexdigest()}
(HERE/'input_reuse.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
print('Reused three unchanged guarded direct-XID source files.')
