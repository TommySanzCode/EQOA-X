#include "fixture.hpp"
#include "owner.hpp"
#include "../scene_bitmap_runtime_native/common_construction.hpp"
#include "../scene_bitmap_runtime_native/scene_owner.hpp"
#include <cstdlib>
#include <cstring>
#include <new>
namespace eqoa::ntgui_scene_frame {namespace {
struct Writer {std::uint8_t*data;std::size_t bytes,used=0;bool okay=true;void span(const void*p,std::size_t n){if(n>bytes-used){okay=false;return;}std::memcpy(data+used,p,n);used+=n;}void word(Word v){span(&v,4);}};
struct Work {retained::Storage storage{};retained::SceneState scene{};std::uint8_t arena[2*1024*1024]{};Owner owner;};
Word get(retained::Object o,std::size_t off){Word v;std::memcpy(&v,o.data+off,4);return v;}
unsigned run(Work&w,const std::uint8_t*font,std::size_t font_bytes,const std::uint8_t*resource,std::size_t resource_bytes,const std::uint8_t*ellipsis,std::size_t ellipsis_bytes,const std::uint8_t*icons,std::size_t icons_bytes,Writer&out){
 if(!font||!font_bytes||!resource||resource_bytes!=0x4fd000-0x4c6aa0||!ellipsis||ellipsis_bytes!=4||!icons||icons_bytes!=3200)return 1;
 auto&s=w.storage;retained::Runtime r;if(r.bind(s,w.arena,sizeof w.arena,640,448)!=retained::Fault::Ok)return 2;
 retained::Resource spans[]={{0x4c6aa0,resource,resource_bytes},{0x503480,ellipsis,ellipsis_bytes},{0x1b8e10,icons,icons_bytes}};const ntgui_text_draw::State cache{0,1,0,0,0,0};
 if(r.text_resources({font,font_bytes},spans,3,cache)!=retained::Fault::Ok)return 3;
 const unsigned char name[]="ApplicationShell";ntgui_bitmap_factory::Property properties[]={{8,0},{10,0},{13,640},{15,448},{0x14,0}};Word root=0;
 if(r.construct({0x1c2a20,0,{name,sizeof name},properties,5},root)!=retained::Fault::Ok)return 4;
 Word handles[4]{};if(retained::construct_common(r,root,spans,3,handles)!=retained::Fault::Ok)return 5;
 ntgui_scene::Input input;input.root=root;std::memcpy(input.text.bytes,resource+0x4f8870-0x4c6aa0,16);std::memcpy(input.pressed.bytes,resource+0x4f8860-0x4c6aa0,16);for(unsigned n=3;n<16;n+=4)input.pressed.bytes[n]=128;std::memcpy(input.decoration,resource+0x4f8980-0x4c6aa0,64);
 if(retained::construct_scene(r,input,{spans,3,0x4c6aa0},w.scene)!=retained::SceneFault::Ok||w.scene.calls!=120||s.factory.count!=73)return 6;
 // The constructor's actual published screen, not an assumed allocation ID.
 const Word screen=w.scene.construction.handles.screen;
 if(!r.find(screen).id||w.owner.bind(r,s,screen,0)!=Status::Ok)return 7;
 out.word(0x31414653);out.word(1);out.word(root);out.word(screen);out.word(Word(s.arena_used));out.word(73);out.word(9);out.word(8);
 const auto snapshot=[&](Value requested){out.word(Word(requested));out.word(Word(requested>>32));out.word(Word(w.owner.status()));out.word(get(r.find(screen),0xa4));out.word(get(r.find(root),0x9d0+0xfd0));out.word(get(r.find(root),0x9d0+0xfcc));out.span(s.factory.classes,sizeof s.factory.classes);out.span(s.geometry_globals,sizeof s.geometry_globals);out.span(w.arena,s.arena_used);};
 snapshot(0);
 const Value requests[]={1,1,0x100000000ull,0,0,1,0};
 for(auto requested:requests){if(w.owner.activate(requested)!=Status::Ok)return 8;snapshot(requested);}
 if(s.property_depth||s.property_allocations!=6||s.property_releases!=6||s.callback_count!=26)return 9;
 return out.okay?0:10;
}
}
unsigned fixture(const std::uint8_t*font,std::size_t font_bytes,const std::uint8_t*resource,std::size_t resource_bytes,const std::uint8_t*ellipsis,std::size_t ellipsis_bytes,const std::uint8_t*icons,std::size_t icons_bytes,std::uint8_t*output,std::size_t capacity,std::size_t&written) noexcept {
 if(!output)return 11;auto*raw=std::malloc(sizeof(Work));if(!raw)return 12;auto*w=::new(raw)Work{};Writer writer{output,capacity};const auto result=run(*w,font,font_bytes,resource,resource_bytes,ellipsis,ellipsis_bytes,icons,icons_bytes,writer);w->~Work();std::free(raw);if(!result)written=writer.used;return result;
}
}
