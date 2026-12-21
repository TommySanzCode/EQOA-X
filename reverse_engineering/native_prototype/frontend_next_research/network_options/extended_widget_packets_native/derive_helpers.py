"""One-time documented derivation; does not write or modify the frozen owner."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
source=HERE.parent/'widget_packets_native/packets.cpp'
raw=source.read_text()
start=raw.index('bool span(');end=raw.index('bool core_front(')
shared=raw[start:end]
old='if(entry!=0x14d998&&entry!=0x1566dc&&entry!=0x156478)return fail(s,Status::UnsupportedEntry);'
assert shared.count(old)==1
shared=shared.replace(old,'if(entry!=0x150200&&entry!=0x166e78&&entry!=0x1669b0)return fail(s,Status::UnsupportedEntry);')
shared=shared.replace('(entry==0x14d998?0x620U:0x908U)','(entry==0x150200?0x810U:0x5ee8U)')
shared=shared.replace('entry!=0x14d998&&read(o.data+0x4ec)>1','entry==0x150200&&read(o.data+0x4ec)>1')
shared=shared.replace('metadata','eqoa::ntgui_packets::metadata')
output=HERE/'shared_helpers.inc'
output.write_text('// Derived from the frozen generic packet helpers; see helper_derivation.json.\n'+shared)
(HERE/'helper_derivation.json').write_text(json.dumps(dict(source=str(source),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),output_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),edits=['Entry/minimum span/bank validation only','Qualify unchanged descriptor metadata namespace'],scope='Private generic helpers copied into the new namespace. Frozen owner remains unchanged.'),indent=2)+'\n')
