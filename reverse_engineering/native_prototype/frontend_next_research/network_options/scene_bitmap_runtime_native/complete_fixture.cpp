#include "complete_fixture.hpp"
#include "common_construction.hpp"
#include "scene_owner.hpp"
#include <cstdlib>
#include <cstring>
#include <new>
namespace eqoa::ntgui_scene_bitmap {namespace {
struct Writer {std::uint8_t* data;std::size_t bytes,used=0;bool okay=true;
 void span(const void*p,std::size_t n){if(n>bytes-used){okay=false;return;}std::memcpy(data+used,p,n);used+=n;}
 void word(Word value){span(&value,4);}
 void object(Object o){word(o.id);word(Word(o.bytes));}
};
struct Work {Storage storage{};SceneState scene{};std::uint8_t arena[2*1024*1024]{};};
unsigned run(Work&w,const std::uint8_t*font,std::size_t font_bytes,const std::uint8_t*resource,std::size_t resource_bytes,const std::uint8_t*ellipsis,std::size_t ellipsis_bytes,const std::uint8_t* icons,std::size_t icons_bytes,Writer&out){
 if(!font||!font_bytes||!resource||resource_bytes!=0x4fd000-0x4c6aa0||!ellipsis||ellipsis_bytes!=4||!icons||icons_bytes!=3200)return 1;
 auto&s=w.storage;Runtime r;if(r.bind(s,w.arena,sizeof w.arena,640,448)!=Fault::Ok)return 2;
 Resource spans[]={{0x4c6aa0,resource,resource_bytes},{0x503480,ellipsis,ellipsis_bytes},{0x1b8e10,icons,icons_bytes}};const ntgui_text_draw::State cache{0,1,0,0,0,0};
 if(r.text_resources({font,font_bytes},spans,3,cache)!=Fault::Ok)return 3;
 const unsigned char name[]="ApplicationShell";ntgui_bitmap_factory::Property properties[]={{8,0},{10,0},{13,640},{15,448},{0x14,0}};Word root=0;
 if(r.construct({0x1c2a20,0,{name,sizeof name},properties,5},root)!=Fault::Ok)return 4;
 Word handles[4]{};if(construct_common(r,root,spans,3,handles)!=Fault::Ok)return 10;
 ntgui_scene::Input input;input.root=root;std::memcpy(input.text.bytes,resource+0x4f8870-0x4c6aa0,16);std::memcpy(input.pressed.bytes,resource+0x4f8860-0x4c6aa0,16);
 for(unsigned n=3;n<16;n+=4)input.pressed.bytes[n]=128;std::memcpy(input.decoration,resource+0x4f8980-0x4c6aa0,64);
 const auto status=construct_scene(r,input,{spans,3,0x4c6aa0},w.scene);auto&scene=w.scene;
 if(status!=SceneFault::Ok||scene.failed_entry||r.failure().fault!=Fault::Ok)return 5;
 if(s.factory.count!=73||s.list_count!=48||s.string_count!=24||scene.calls!=120||s.callback_count!=26||s.property_depth||s.property_allocations!=6||s.property_releases!=6||s.property_rollbacks)return 6;
 out.word(0x31525042);out.word(1);out.word(Word(status));out.word(scene.failed_entry);out.word(root);out.word(Word(s.arena_used));out.word(Word(s.factory.count));out.word(s.list_count);out.word(s.string_count);out.word(s.callback_count);out.word(scene.calls);out.word(scene.property_count);
 out.word(s.allocations);out.word(s.packet_allocations);out.word(s.resource_calls);out.word(s.hooks);out.word(s.methods);out.word(s.property_calls);out.word(s.property_allocations);out.word(s.property_releases);out.word(s.property_rollbacks);out.word(s.registrations);out.word(s.index.id);out.word(s.packets.context);
 for(auto id:handles)out.word(id);out.word(s.common_ready?1:0);out.word(Word(s.common_state.status));out.word(s.common_state.completed_calls);
 out.span(s.factory.classes,sizeof s.factory.classes);out.span(s.geometry_globals,sizeof s.geometry_globals);out.span(s.index.bytes,sizeof s.index.bytes);
 for(std::size_t i=0;i<s.factory.count;++i)out.object(s.factory.objects[i]);
 for(Word i=0;i<s.list_count;++i)out.object(s.list_nodes[i]);
 for(Word i=0;i<s.string_count;++i){out.word(s.strings[i].image.id);out.word(Word(s.strings[i].image.bytes));out.word(s.strings[i].live?1:0);}
 for(Word i=0;i<s.callback_count;++i)out.object(s.callback_objects[i]);
 out.span(scene.events,scene.calls*sizeof(SceneEvent));out.span(scene.property_trace,scene.property_count*sizeof(ntgui_scene::Property));out.span(w.arena,s.arena_used);
 return out.okay?0:7;
}
}
unsigned complete_fixture(const std::uint8_t*font,std::size_t font_bytes,const std::uint8_t*resource,std::size_t resource_bytes,const std::uint8_t*ellipsis,std::size_t ellipsis_bytes,const std::uint8_t*icons,std::size_t icons_bytes,std::uint8_t*output,std::size_t capacity,std::size_t&written) noexcept {
 if(!output||capacity<4)return 8;auto*raw=std::malloc(sizeof(Work));if(!raw)return 9;auto*w=::new(raw)Work{};Writer writer{output,capacity};const auto result=run(*w,font,font_bytes,resource,resource_bytes,ellipsis,ellipsis_bytes,icons,icons_bytes,writer);w->~Work();std::free(raw);if(!result)written=writer.used;return result;
}
}
