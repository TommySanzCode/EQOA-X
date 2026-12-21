extern "C" void bup_debug_mark(unsigned,unsigned,unsigned);
#include "fixture.hpp"
#include "owner.hpp"
#include "../scene_bitmap_runtime_native/common_construction.hpp"
#include "../scene_bitmap_runtime_native/scene_owner.hpp"
#include <cstdlib>
#include <cstring>
#include <new>
namespace eqoa::ntgui_scene_primitive_updates {namespace {
struct Writer {std::uint8_t*data;std::size_t bytes,used=0;bool okay=true;void span(const void*p,std::size_t n){if(n>bytes-used){okay=false;return;}std::memcpy(data+used,p,n);used+=n;}void word(Word v){span(&v,4);}};
struct Work {retained::Storage storage{};retained::SceneState scene{};alignas(16)std::uint8_t arena[2*1024*1024]{};Owner owner;alignas(16)std::uint8_t pixels[640*448*4]{};};
Word get(retained::Object o,Word off){Word v;std::memcpy(&v,o.data+off,4);return v;}
void snapshot(Work&w,Writer&out){const auto&f=w.owner.frame_state();const auto&r=w.owner.root_frame_state();const auto&p=w.owner.pump_state();const Word header[]={Word(w.owner.status()),w.owner.failed_entry(),Word(f.status),f.failed_at,Word(r.status),r.failed_at,Word(p.status),p.failed_at,p.popped,Word(w.storage.arena_used),Word(w.owner.draw_state().status),w.owner.draw_state().failed_at};out.span(header,sizeof header);out.span(w.storage.factory.classes,sizeof w.storage.factory.classes);out.span(w.storage.geometry_globals,sizeof w.storage.geometry_globals);out.span(w.owner.draw_globals(),12);out.span(w.arena,w.storage.arena_used);out.word(w.owner.queue_id());out.span(w.owner.queue_record(),12);out.span(w.owner.queue_tags(),8192);}
unsigned run(Work&w,const std::uint8_t*font,std::size_t font_bytes,const std::uint8_t*resource,std::size_t resource_bytes,const std::uint8_t*ellipsis,std::size_t ellipsis_bytes,const std::uint8_t*icons,std::size_t icons_bytes,Writer&out){
 if(!font||!font_bytes||!resource||resource_bytes!=0x4fd000-0x4c6aa0||!ellipsis||ellipsis_bytes!=4||!icons||icons_bytes!=3200)return 1;
 bup_debug_mark(2,0,0);auto&s=w.storage;retained::Runtime runtime;if(runtime.bind(s,w.arena,sizeof w.arena,640,448)!=retained::Fault::Ok)return 2;const retained::Resource spans[]={{0x4c6aa0,resource,resource_bytes},{0x503480,ellipsis,ellipsis_bytes},{0x1b8e10,icons,icons_bytes}};const ntgui_text_draw::State cache{0,1,0,0,0,0};if(runtime.text_resources({font,font_bytes},spans,3,cache)!=retained::Fault::Ok)return 3;
 const unsigned char name[]="ApplicationShell";ntgui_bitmap_factory::Property properties[]={{8,0},{10,0},{13,640},{15,448},{0x14,0}};Word rootId=0;if(runtime.construct({0x1c2a20,0,{name,sizeof name},properties,5},rootId)!=retained::Fault::Ok)return 4;
 Word common[4]{};if(retained::construct_common(runtime,rootId,spans,3,common)!=retained::Fault::Ok)return 5;ntgui_scene::Input input;input.root=rootId;std::memcpy(input.text.bytes,resource+0x4f8870-0x4c6aa0,16);std::memcpy(input.pressed.bytes,resource+0x4f8860-0x4c6aa0,16);for(unsigned i=3;i<16;i+=4)input.pressed.bytes[i]=128;std::memcpy(input.decoration,resource+0x4f8980-0x4c6aa0,64);
 if(retained::construct_scene(runtime,input,{spans,3,0x4c6aa0},w.scene)!=retained::SceneFault::Ok||s.factory.count!=73||s.callback_count!=26||w.scene.calls!=120)return 6;
 bup_debug_mark(5,0,0);const ntgui_scene_events::Services resources{};const auto screen=w.scene.construction.handles.screen;if(w.owner.bind(runtime,s,screen,0,640,448,resources)!=OwnerStatus::Ok)return 7;
 const auto root=runtime.find(rootId);const Word header[]={0x31505542,1,rootId,screen,Word(s.arena_used),73,get(root,0x19a0),2};out.span(header,sizeof header);snapshot(w,out);
 bup_debug_mark(7,0,rootId);if(w.owner.process(rootId)!=OwnerStatus::UpdateFailure||w.owner.failed_entry()!=0x1621bc||w.owner.pump_state().status!=Status::Ok||w.owner.pump_state().popped!=50||get(root,0x19a0)!=0||runtime.failure().entry!=0x1621bc)return 8;
 snapshot(w,out);
 bup_debug_mark(30,0,0);const auto&p=w.owner.primitive_state();if(p.status!=ntgui_primitive_updates::Status::Ok||p.failed_at||p.completed_services!=5||p.depth||p.busy)return 13;const Word updated[]={Word(p.status),p.failed_at,p.completed_services,p.depth,Word(p.busy),0,0,0};out.span(updated,sizeof updated);
 const ntgui_packet_render::Target target{w.pixels,sizeof w.pixels,640,448,2560};if(w.owner.render(target)!=ntgui_packet_render::Status::Ok)return 12;bup_debug_mark(31,0,0);const auto&r=w.owner.render_state();
 const Word rendered[]={Word(r.status),r.failed_at,r.calls,r.gif_tags,r.registers,r.triangles,r.degenerate,Word(r.pixels),Word(r.pixels>>32),r.context.origin_x16,r.context.origin_y16,Word(r.rgbaq)};out.span(rendered,sizeof rendered);out.span(w.pixels,sizeof w.pixels);return out.okay?0:9;
}
}
unsigned fixture(const std::uint8_t*font,std::size_t font_bytes,const std::uint8_t*resource,std::size_t resource_bytes,const std::uint8_t*ellipsis,std::size_t ellipsis_bytes,const std::uint8_t*icons,std::size_t icons_bytes,std::uint8_t*output,std::size_t capacity,std::size_t&written) noexcept {
 if(!output)return 10;bup_debug_mark(3,unsigned(sizeof(Work)),16);auto*raw=std::malloc(sizeof(Work));if(!raw)return 11;bup_debug_mark(4,unsigned(sizeof(Work)),unsigned(reinterpret_cast<std::uintptr_t>(raw)));auto*w=::new(raw)Work{};Writer writer{output,capacity};const auto result=run(*w,font,font_bytes,resource,resource_bytes,ellipsis,ellipsis_bytes,icons,icons_bytes,writer);w->~Work();std::free(raw);if(!result)written=writer.used;return result;
}
}
