"""Reuse verified scene construction only; replace the execution with real frame pumping."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;PRIOR=HERE.parent/'scene_event_runtime_native'
p=PRIOR/'fixture.cpp';text=p.read_text();start=text.index('unsigned run(Work&');end=text.index(' w.resources.storage=&s;',start);construction=text[start:end]
for name in('fixture.cpp','test_fixture.cpp'):
 if(HERE/name).exists():raise FileExistsError(HERE/name)
prefix='''#include "fixture.hpp"
#include "owner.hpp"
#include "../scene_bitmap_runtime_native/common_construction.hpp"
#include "../scene_bitmap_runtime_native/scene_owner.hpp"
#include <cstdlib>
#include <cstring>
#include <new>
namespace eqoa::ntgui_scene_pump {namespace {
struct Writer {std::uint8_t*data;std::size_t bytes,used=0;bool okay=true;void span(const void*p,std::size_t n){if(n>bytes-used){okay=false;return;}std::memcpy(data+used,p,n);used+=n;}void word(Word v){span(&v,4);}};
struct Work {retained::Storage storage{};retained::SceneState scene{};alignas(16)std::uint8_t arena[2*1024*1024]{};Owner owner;};
Word get(retained::Object o,Word off){Word v;std::memcpy(&v,o.data+off,4);return v;}
void snapshot(Work&w,Writer&out){const auto&f=w.owner.frame_state();const auto&r=w.owner.root_frame_state();const auto&p=w.owner.pump_state();const Word header[]={Word(w.owner.status()),w.owner.failed_entry(),Word(f.status),f.failed_at,Word(r.status),r.failed_at,Word(p.status),p.failed_at,p.popped,Word(w.storage.arena_used)};out.span(header,sizeof header);out.span(w.storage.factory.classes,sizeof w.storage.factory.classes);out.span(w.storage.geometry_globals,sizeof w.storage.geometry_globals);out.span(w.arena,w.storage.arena_used);}
'''
suffix=''' const ntgui_scene_events::Services resources{};const auto screen=w.scene.construction.handles.screen;if(w.owner.bind(runtime,s,screen,0,640,448,resources)!=OwnerStatus::Ok)return 7;
 const auto root=runtime.find(rootId);const Word header[]={0x31504d50,1,rootId,screen,Word(s.arena_used),73,get(root,0x19a0),2};out.span(header,sizeof header);snapshot(w,out);
 if(w.owner.process(rootId)!=OwnerStatus::UnsupportedMethod||w.owner.failed_entry()!=0x14fcfc||w.owner.pump_state().status!=Status::Ok||w.owner.pump_state().popped!=50||get(root,0x19a0)!=0||runtime.failure().fault!=retained::Fault::Ok)return 8;
 snapshot(w,out);return out.okay?0:9;
}
}
unsigned fixture(const std::uint8_t*font,std::size_t font_bytes,const std::uint8_t*resource,std::size_t resource_bytes,const std::uint8_t*ellipsis,std::size_t ellipsis_bytes,const std::uint8_t*icons,std::size_t icons_bytes,std::uint8_t*output,std::size_t capacity,std::size_t&written) noexcept {
 if(!output)return 10;auto*raw=std::malloc(sizeof(Work));if(!raw)return 11;auto*w=::new(raw)Work{};Writer writer{output,capacity};const auto result=run(*w,font,font_bytes,resource,resource_bytes,ellipsis,ellipsis_bytes,icons,icons_bytes,writer);w->~Work();std::free(raw);if(!result)written=writer.used;return result;
}
}
'''
(HERE/'fixture.cpp').write_text(prefix+construction+suffix,encoding='utf-8',newline='\n')
driver=(PRIOR/'test_fixture.cpp').read_text().replace('ntgui_scene_events','ntgui_scene_pump').replace('scene events: %zu bytes; actual73 widgets,3 allocations,2 frees; stops in repeat callback at registered action','scene pump: %zu bytes; actual73 widgets,50 construction events consumed; stops before Shell rendering')
(HERE/'test_fixture.cpp').write_text(driver,encoding='utf-8',newline='\n')
(HERE/'fixture_derivation.json').write_text(json.dumps(dict(source_pins={str(q):hashlib.sha256(q.read_bytes()).hexdigest()for q in(p,PRIOR/'test_fixture.cpp')},scope='Preserved actual scene construction; new execution performs original normal frame/pump until unimplemented inherited Shell rendering.'),indent=2)+'\n',encoding='utf-8',newline='\n')
