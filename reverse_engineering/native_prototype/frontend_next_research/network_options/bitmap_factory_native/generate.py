"""Nine-class retained factory successor; frozen root and property owners stay intact."""
from pathlib import Path
import hashlib,importlib.util,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;OLD=BASE/'root_class_native'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
sealed=json.loads((OLD/'handoff.json').read_text());copied={}
for name in('factory.hpp','factory.cpp','factory_bridge.cpp','root_properties.hpp','root_properties.cpp'):
 p=OLD/name;assert sealed['pins'][str(p)]==sha(p),p;copied[str(p)]=sha(p)
 text=p.read_text(encoding='utf-8').replace('ntgui_root_factory','ntgui_bitmap_factory').replace('ntgui_root_properties','ntgui_bitmap_root_properties')
 if name=='root_properties.hpp':text=text.replace('../widget_properties_native/properties.hpp','bitmap_properties.hpp').replace('using namespace ntgui_properties;','using namespace ntgui_bitmap_factory_properties;')
 if name=='root_properties.cpp':text=text.replace('ntgui_properties::','ntgui_bitmap_factory_properties::')
 if name=='factory.hpp':text=text.replace('class_count=8,','class_count=9,').replace('chain[8]','chain[9]')
 if name=='factory.cpp':text=text.replace('Other seven original','Other eight original')
 (HERE/name).write_text(text,encoding='utf-8')
bitmap=BASE/'bitmap_properties_native'
for name in('properties.cpp','metadata.inc'):
 p=bitmap/name;copied[str(p)]=sha(p);text=p.read_text(encoding='utf-8').replace('ntgui_bitmap_properties','ntgui_bitmap_factory_properties').replace('"properties.hpp"','"bitmap_properties.hpp"').replace('"metadata.inc"','"bitmap_metadata.inc"')
 (HERE/('bitmap_properties.cpp'if name=='properties.cpp'else'bitmap_metadata.inc')).write_text(text,encoding='utf-8')
(HERE/'bitmap_properties.hpp').write_text('#pragma once\n#include "../widget_properties_native/properties.hpp"\nnamespace eqoa::ntgui_bitmap_factory_properties {\nusing Status=ntgui_properties::Status;using Object=ntgui_properties::Object;using Property=ntgui_properties::Property;\nstd::uint32_t object_bytes(std::uint32_t) noexcept;\nStatus defaults(Object,std::uint32_t,bool chain=true) noexcept;\nStatus apply(Object,std::uint32_t,const Property*,std::size_t,bool chain=true) noexcept;\n}\n',encoding='utf-8')
spec=importlib.util.spec_from_file_location('bitmap_factory_elf',BASE/'initial_input_contract/source_pin.py');elf=importlib.util.module_from_spec(spec);spec.loader.exec_module(elf);raw=elf.original()
prior=json.loads((OLD/'factory_derivation.json').read_text());classes=prior['classes'];blob=elf.raw(raw,0x1c59f0,0x150);words=struct.unpack('<84I',blob)
assert words[0]==0x1c4208 and words[0x44//4]==0xec0 and words[0x48//4]==0x15da18 and words[0x4c//4]==0x15da20
# Exact original class-init words include its own live callback range/count.
assert elf.raw(raw,0x15da18,8)==bytes.fromhex('0800e00300000000')
assert elf.raw(raw,0x15da20,28)==bytes.fromhex('f0ffbd27280185240000bfff010006240000bfdfa82c05081000bd27')
classes=[*classes,dict(id=0x1c59f0,bytes=0xec0,raw_hex=blob.hex(),sha256=hashlib.sha256(blob).hexdigest(),inherit_first=0x128,inherit_count=1)]
rows=[]
for c in classes:
 b=bytes.fromhex(c['raw_hex']);assert b==elf.raw(raw,c['id'],0x150);w=struct.unpack('<84I',b);assert w[c['inherit_first']//4+c['inherit_count']-1]==0xffffffff
 rows.append(' {0x%xu,%du,%du,{{%s}}},'%(c['id'],c['inherit_first']//4,c['inherit_count'],','.join('0x%08xu'%v for v in w)))
(HERE/'metadata.inc').write_text('// Original nine class images, including ApplicationShell and SimpleBmp.\nstatic constexpr Definition definitions[] = {\n'+'\n'.join(rows)+'\n};\n',encoding='utf-8')
report=dict(status='generated',classes=classes,source_pins={**copied,str(Path(__file__)):sha(Path(__file__)),str(OLD/'factory_derivation.json'):sha(OLD/'factory_derivation.json'),str(elf.ELF):sha(elf.ELF),str(BASE/'bitmap_properties_native/handoff.json'):sha(BASE/'bitmap_properties_native/handoff.json')},scope='Generic class/factory ownership only; concrete hooks and resources are required services. No complete bitmap or scene rendering claim.')
(HERE/'derivation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(dict(status='generated',classes=len(classes))))
