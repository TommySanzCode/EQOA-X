#include "fixture.hpp"
#include "owner.hpp"
#include "../scene_bitmap_runtime_native/common_construction.hpp"
#include "../scene_bitmap_runtime_native/scene_owner.hpp"
#include <cstdlib>
#include <cstring>
#include <new>
namespace eqoa::ntgui_scene_bitmap_textures {namespace {
struct Writer {std::uint8_t*data;std::size_t bytes,used=0;bool okay=true;void span(const void*p,std::size_t n){if(n>bytes-used){okay=false;return;}std::memcpy(data+used,p,n);used+=n;}void word(Word v){span(&v,4);}};
struct Work {retained::Storage storage{};retained::SceneState scene{};alignas(16)std::uint8_t arena[2*1024*1024]{};Owner owner;alignas(16)std::uint8_t vram[4194304]{},resident[131072]{},scratch[4194304]{},scratch_resident[131072]{};alignas(16)std::uint8_t pixels[640*448*4]{};};
Word get(retained::Object o,Word off){Word v;std::memcpy(&v,o.data+off,4);return v;}
void snapshot(Work&w,Writer&out){const auto&f=w.owner.frame_state();const auto&r=w.owner.root_frame_state();const auto&p=w.owner.pump_state();const Word header[]={Word(w.owner.status()),w.owner.failed_entry(),Word(f.status),f.failed_at,Word(r.status),r.failed_at,Word(p.status),p.failed_at,p.popped,Word(w.storage.arena_used),Word(w.owner.draw_state().status),w.owner.draw_state().failed_at};out.span(header,sizeof header);out.span(w.storage.factory.classes,sizeof w.storage.factory.classes);out.span(w.storage.geometry_globals,sizeof w.storage.geometry_globals);out.span(w.owner.draw_globals(),12);out.span(w.arena,w.storage.arena_used);out.word(w.owner.queue_id());out.span(w.owner.queue_record(),12);out.span(w.owner.queue_tags(),8192);out.span(w.storage.core_table,sizeof w.storage.core_table);out.word(w.storage.core_guard);out.span(&w.storage.text_state,16);out.span(w.owner.font_color(),16);}
unsigned run(Work&w,const std::uint8_t*font,std::size_t font_bytes,const std::uint8_t*resource,std::size_t resource_bytes,const std::uint8_t*ellipsis,std::size_t ellipsis_bytes,const std::uint8_t*icons,std::size_t icons_bytes,Writer&out){
 if(!font||!font_bytes||!resource||resource_bytes!=0x4fd000-0x4c6aa0||!ellipsis||ellipsis_bytes!=4||!icons||icons_bytes!=3200)return 1;
 auto&s=w.storage;retained::Runtime runtime;if(runtime.bind(s,w.arena,sizeof w.arena,640,448)!=retained::Fault::Ok)return 2;const retained::Resource spans[]={{0x4c6aa0,resource,resource_bytes},{0x503480,ellipsis,ellipsis_bytes},{0x1b8e10,icons,icons_bytes}};const ntgui_text_draw::State cache{0,1,0,0,0,0};if(runtime.text_resources({font,font_bytes},spans,3,cache)!=retained::Fault::Ok)return 3;
 const unsigned char name[]="ApplicationShell";ntgui_bitmap_factory::Property properties[]={{8,0},{10,0},{13,640},{15,448},{0x14,0}};Word rootId=0;if(runtime.construct({0x1c2a20,0,{name,sizeof name},properties,5},rootId)!=retained::Fault::Ok)return 4;
 Word common[4]{};if(retained::construct_common(runtime,rootId,spans,3,common)!=retained::Fault::Ok)return 5;ntgui_scene::Input input;input.root=rootId;std::memcpy(input.text.bytes,resource+0x4f8870-0x4c6aa0,16);std::memcpy(input.pressed.bytes,resource+0x4f8860-0x4c6aa0,16);for(unsigned i=3;i<16;i+=4)input.pressed.bytes[i]=128;std::memcpy(input.decoration,resource+0x4f8980-0x4c6aa0,64);
 if(retained::construct_scene(runtime,input,{spans,3,0x4c6aa0},w.scene)!=retained::SceneFault::Ok||s.factory.count!=73||s.callback_count!=26||w.scene.calls!=120)return 6;
 const ntgui_scene_events::Services resources{};const auto screen=w.scene.construction.handles.screen;if(w.owner.bind(runtime,s,screen,0,640,448,resources,{font,font_bytes})!=OwnerStatus::Ok)return 7;
 const auto root=runtime.find(rootId);const Word header[]={0x31585442,1,rootId,screen,Word(s.arena_used),73,get(root,0x19a0),2};out.span(header,sizeof header);snapshot(w,out);
 const auto processed=w.owner.process(rootId);(void)processed;if(w.owner.pump_state().status!=Status::Ok||w.owner.pump_state().popped!=50||get(root,0x19a0)!=0)return 8;

 snapshot(w,out);
 const auto&p=w.owner.primitive_state();const Word updated[]={Word(p.status),p.failed_at,p.completed_services,p.depth,Word(p.busy),Word(alignof(Work)),Word(reinterpret_cast<std::uintptr_t>(&w)&(alignof(Work)-1)),Word(alignof(Work)-1)};out.span(updated,sizeof updated);
 const auto&b=w.owner.button_state();const Word button[]={Word(b.status),b.failed_at,b.completed_services,Word(b.busy)};out.span(button,sizeof button);
 const auto&pn=w.owner.pane_state();const Word pane[]={Word(pn.status),pn.failed_at,pn.completed_services,pn.depth,Word(pn.busy),0,0,0};out.span(pane,sizeof pane);
 const auto&ms=w.owner.mesh_state();const Word mesh[]={Word(ms.status),ms.failed_at,ms.color_writes,ms.coordinate_writes,ms.copied_bytes,0};out.span(mesh,sizeof mesh);
 const auto*lo=w.owner.label_observation();out.span(lo,32);
 const auto&paint=w.owner.paint_state();const auto&pp=w.owner.primitive_paint_state();const Word painted[]={Word(paint.status),paint.failed_at,paint.completed_services,Word(paint.busy),Word(pp.status),pp.failed_at,pp.completed_services,Word(pp.busy)};out.span(painted,32);out.span(w.owner.text_observation(),16);
 const auto&bm=w.owner.bitmap_state();const Word bitmap[]={Word(bm.status),bm.failed_at,bm.completed_services,bm.color_writes,bm.coordinate_writes,bm.uv_writes,Word(bm.busy),0};out.span(bitmap,32);
 const auto&bd=w.owner.bitmap_draw_state();const Word drawn[]={Word(bd.status),bd.failed_at,bd.completed_services,Word(bd.busy)};out.span(drawn,16);
 const auto&bu=w.owner.bitmap_upload_state();const Word uploaded[]={Word(bu.status),bu.failed_at,bu.writes,Word(bu.busy)};out.span(uploaded,16);
 const ntgui_packet_texture_render::Target target{w.pixels,sizeof w.pixels,640,448,2560};const ntgui_packet_texture_render::Source source{0x1b8e10,icons,icons_bytes};const ntgui_packet_texture_render::Images images{&source,1};const ntgui_packet_texture_render::Storage memory{{w.vram,sizeof w.vram},{w.resident,sizeof w.resident},{w.scratch,sizeof w.scratch},{w.scratch_resident,sizeof w.scratch_resident}};
 if(w.owner.render(images,memory,target)!=ntgui_packet_texture_render::Status::Ok)return 12;const auto&r=w.owner.render_state();
 const Word rendered[]={Word(r.status),r.failed_at,r.calls,r.gif_tags,r.registers,r.triangles,r.degenerate,Word(r.pixels),Word(r.pixels>>32),r.context.origin_x16,r.context.origin_y16,Word(r.rgbaq),r.uploads,Word(r.uploaded_pixels),Word(r.uploaded_pixels>>32),Word(r.texture_taps),Word(r.texture_taps>>32),Word(r.covered_pixels),Word(r.covered_pixels>>32),r.transfer_words,r.transfer_done,0,0,0};out.span(rendered,sizeof rendered);out.span(w.pixels,sizeof w.pixels);out.span(w.vram,sizeof w.vram);out.span(w.resident,sizeof w.resident);return out.okay?0:9;
}
}
unsigned fixture(const std::uint8_t*font,std::size_t font_bytes,const std::uint8_t*resource,std::size_t resource_bytes,const std::uint8_t*ellipsis,std::size_t ellipsis_bytes,const std::uint8_t*icons,std::size_t icons_bytes,std::uint8_t*output,std::size_t capacity,std::size_t&written) noexcept {
 if(!output)return 10;constexpr std::size_t alignment=alignof(Work);auto*raw=std::malloc(sizeof(Work)+alignment-1);if(!raw)return 11;const auto address=reinterpret_cast<std::uintptr_t>(raw);if(address>UINTPTR_MAX-(alignment-1)){std::free(raw);return 14;}auto*aligned=reinterpret_cast<void*>((address+alignment-1)&~std::uintptr_t(alignment-1));auto*w=::new(aligned)Work{};Writer writer{output,capacity};const auto result=run(*w,font,font_bytes,resource,resource_bytes,ellipsis,ellipsis_bytes,icons,icons_bytes,writer);w->~Work();std::free(raw);if(!result)written=writer.used;return result;
}
}
