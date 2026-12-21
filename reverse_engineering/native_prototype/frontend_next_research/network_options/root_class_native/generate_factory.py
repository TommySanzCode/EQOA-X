"""Derive a separate eight-class factory; never modify the frozen seven-class owner."""
from pathlib import Path
import hashlib,importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;OLD=BASE/'factory_lifecycle_native'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
pin=json.loads((OLD/'handoff.json').read_text())
for p in ('factory.hpp','factory.cpp','bridge.cpp'):
 # The prior seal may use relative or absolute paths; require its exact input.
 matches=[d for n,d in pin.get('pins',pin.get('files',{})).items()if Path(n).name==p]
 assert matches and sha(OLD/p)in matches,p
spec=importlib.util.spec_from_file_location('root_source_elf',BASE/'initial_input_contract/source_pin.py');elf=importlib.util.module_from_spec(spec);spec.loader.exec_module(elf);data=elf.original()
header=(OLD/'factory.hpp').read_text().replace('eqoa::ntgui_factory','eqoa::ntgui_root_factory').replace('class_count=7,','class_count=8,').replace('words[80]','words[84]').replace('chain[7]','chain[8]')
cpp=(OLD/'factory.cpp').read_text().replace('eqoa::ntgui_factory','eqoa::ntgui_root_factory').replace('#include "factory.hpp"','#include "factory.hpp"\n#include "root_properties.hpp"').replace('ntgui_properties::defaults','ntgui_root_properties::defaults').replace('ntgui_properties::apply','ntgui_root_properties::apply').replace('Other six original','Other seven original')
(HERE/'factory.hpp').write_text(header);(HERE/'factory.cpp').write_text(cpp)
(HERE/'factory_bridge.cpp').write_text((OLD/'bridge.cpp').read_text().replace('eqoa::ntgui_factory','eqoa::ntgui_root_factory'))
classes=(0x1c28b0,0x1c4208,0x1c6400,0x1c37d8,0x1c7478,0x1c2d08,0x1c2bb0,0x1c2a20)
ranges={0x14d328:(0x74,43),0x15645c:(0x120,1),0x161d78:(0x128,1),0x15440c:(0x128,2),0x166994:(0x128,1),0x1513f0:(0x13c,1),0x14fc40:(0x120,7),0x14f2f8:(0x144,3)}
rows=[];proof=[]
for address in classes:
 raw=elf.raw(data,address,0x150);words=struct.unpack('<84I',raw);start,count=ranges[words[0x4c//4]]
 rows.append(' {0x%xu,%du,%du,{{%s}}},'%(address,start//4,count,','.join('0x%08xu'%v for v in words)))
 proof.append(dict(id=address,bytes=words[0x44//4],raw_hex=raw.hex(),sha256=hashlib.sha256(raw).hexdigest(),inherit_first=start,inherit_count=count))
(HERE/'metadata.inc').write_text('// Original eight class images, including ApplicationShell.\nstatic constexpr Definition definitions[] = {\n'+'\n'.join(rows)+'\n};\n')
properties=elf.raw(data,0x1c29d0,80);defaults=elf.raw(data,0x502eb8,24)
assert struct.unpack('<5I',properties[:20])==(0x180,4,0x15260c,0x9ac,0x502eb8)
result=dict(original_elf=str(elf.ELF),original_sha256=elf.ELF_SHA,classes=proof,root_property_table=properties.hex(),root_defaults=defaults.hex(),copied_inputs={str(OLD/p):sha(OLD/p)for p in ('factory.hpp','factory.cpp','bridge.cpp')},changes=['Separate namespace and generated files.','Eight classes, 84 words per class, eight ancestry slots.','Root own properties delegate to a separate guarded adapter; prior seven classes use the frozen property implementation.'])
(HERE/'factory_derivation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(classes=len(classes),root_bytes=proof[-1]['bytes'])))
