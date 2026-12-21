"""Retain the independent instruction oracle, removing the now-owned15dac4 stop."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;PRIOR=HERE.parent/'scene_bitmap_updates_runtime/probe_original.py'
t=PRIOR.read_text();assert '0x15dac4,'in t;t=t.replace('0x15dac4,','').replace('0x31554d42','0x31585442').replace('self.steps>=200000','self.steps>=4000000').replace('Bitmap inherited/color/geometry/UV update','Bitmap inherited/color/geometry/UV update and actual draw/upload headers')
p=HERE/'probe_original.py';report=dict(source=str(PRIOR),sha256=hashlib.sha256(PRIOR.read_bytes()).hexdigest(),scope=__doc__)
if '--verify'in sys.argv:assert p.read_text()==t and json.loads((HERE/'probe_derivation.json').read_text())==report
else:
 assert not p.exists();p.write_text(t,encoding='utf-8',newline='\n');(HERE/'probe_derivation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
print('Original probe derivation verified'if '--verify'in sys.argv else 'Original probe derived')
