"""Derive an isolated root-capable owner, preserving both frozen predecessors."""
from pathlib import Path
import hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;OLD=BASE/'scene_runtime_native';ROOT=BASE/'root_class_native';CHILD=BASE/'factory_lifecycle_native'
if(HERE/'runtime.cpp').exists():raise FileExistsError('Derivation is one-shot; preserve later source-backed additions')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
pins={}
for parent in(OLD,ROOT):
 seal=json.loads((parent/'handoff.json').read_text())
 for name,digest in seal['pins'].items():assert sha(Path(name))==digest,name
 pins[str(parent/'handoff.json')]=sha(parent/'handoff.json')
def read(parent,name):
 p=parent/name;pins[str(p)]=sha(p);return p.read_text()
for name in('children.hpp','children.cpp'):
 text=read(CHILD,name).replace('eqoa::ntgui_factory','eqoa::ntgui_root_factory').replace('#include "factory.hpp"','#include "../root_class_native/factory.hpp"')
 (HERE/name).write_text(text)
for name in('runtime.hpp','runtime.cpp'):
 text=read(OLD,name).replace('eqoa::ntgui_runtime','eqoa::ntgui_scene_root').replace('ntgui_factory','ntgui_root_factory').replace('../factory_lifecycle_native/factory.hpp','../root_class_native/factory.hpp').replace('../factory_lifecycle_native/children.hpp','children.hpp')
 text=text.replace('0x1c2d08,0x1c2bb0};','0x1c2d08,0x1c2bb0,0x1c2a20};').replace('i<7','i<8').replace('steps>7','steps>8').replace('regions[24]','regions[25]')
 if name=='runtime.hpp':
  text=text.replace('#include "children.hpp"','#include "children.hpp"\n#include "../root_class_native/root.hpp"')
  text=text.replace(' bool geometry(Word,Word,Word=0,Word=0) noexcept;',' bool geometry(Word,Word,Word=0,Word=0) noexcept;\n bool root(Word,Word) noexcept;\n static bool root_release_cb(void*,Word);')
 else:
  text=text.replace(' ++storage_->hooks;',' ++storage_->hooks;\n if(entry==0x14f314||entry==0x14f33c||entry==0x14f3b4)return root(entry,o.id);')
  text=text.replace(' if(count==0&&entry==0x14e9e4)', ' if(count==0&&(entry==0x14f314||entry==0x14f33c||entry==0x14f3b4||entry==0x14f934||entry==0x151f5c))return root(entry,object);\n if(count==0&&entry==0x14e9e4)')
  extra='''
bool Runtime::root_release_cb(void*u,Word head){return static_cast<Runtime*>(u)->fail(Fault::UnsupportedCallbacks,0x151464,head);}
bool Runtime::root(Word entry,Word object) noexcept {
 if(service_depth_>=32)return fail(Fault::ComponentFailure,entry,object,Word(ntgui_live_geometry::Status::TraversalLimit));
 ++service_depth_;auto&s=*storage_;ntgui_root::Region regions[25];std::size_t count=0;
 for(std::size_t offset=0;offset<s.arena_bytes;offset+=1048576){const auto left=s.arena_bytes-offset;regions[count++]={Word(0x4000000+offset),s.arena+offset,left>1048576?1048576:left};}
 for(unsigned i=0;i<8;++i)regions[count++]={classes[i],reinterpret_cast<std::uint8_t*>(s.factory.classes+i),sizeof(ntgui_root_factory::ClassImage)};
 regions[count++]={0x502ed4,reinterpret_cast<std::uint8_t*>(s.geometry_globals),sizeof(s.geometry_globals)};
 ntgui_root::World world{regions,count};ntgui_root::State state;const ntgui_root::Services services{this,root_release_cb};
 const auto status=ntgui_root::run(state,world,services,s.index,entry,object);--service_depth_;
 return status==ntgui_root::Status::Ok||fail(Fault::ComponentFailure,state.failed_at,object,Word(status));
}
'''
  text=text.replace('bool Runtime::link_allocate_cb',extra+'\nbool Runtime::link_allocate_cb')
 (HERE/name).write_text(text)
test=read(OLD,'test_runtime.cpp').replace('eqoa::ntgui_runtime','eqoa::ntgui_scene_root').replace('eqoa::ntgui_factory','eqoa::ntgui_root_factory')
(HERE/'test_regression.cpp').write_text(test)
report=dict(pins=pins,changes=['Separate runtime namespace and retained eight-class Factory.','Mechanically derived original Children owner uses identical extended Factory types.','Root lifecycle dispatch uses the frozen root component; callback destruction remains explicit unsupported owner service.','Live class images and geometry worlds include all eight original classes.','Prior runtime integration assertions are preserved as a separate regression source.'])
(HERE/'derivation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='prepared',inputs=len(pins))))
