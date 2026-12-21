#include "fixture.hpp"
#include "owner.hpp"
#include "../scene_bitmap_runtime_native/common_construction.hpp"
#include "../scene_bitmap_runtime_native/scene_owner.hpp"
#include <cstdlib>
#include <cstring>
#include <new>
namespace eqoa::ntgui_scene_events {namespace {
struct Writer {std::uint8_t*data;std::size_t bytes,used=0;bool okay=true;void span(const void*p,std::size_t n){if(n>bytes-used){okay=false;return;}std::memcpy(data+used,p,n);used+=n;}void word(Word v){span(&v,4);}};
struct ResourceOwner {
 retained::Storage*storage=nullptr;struct Slot {Id id=0;bool live=false;};Slot slots[32]{};Word count=0,balance=0,allocations=0,releases=0,errors=0,used=0,trace[128][4]{};
 bool record(Word entry,Id id,Word arg){if(used==128)return false;trace[used][0]=entry;trace[used][1]=id;trace[used][2]=arg;trace[used][3]=balance;++used;return true;}
 static bool live(void*u,Id id,bool&out){auto&r=*static_cast<ResourceOwner*>(u);out=false;for(Word i=0;i<r.count;++i)if(r.slots[i].id==id){out=r.slots[i].live;return true;}for(Word i=0;i<r.storage->callback_count;++i)if(r.storage->callback_objects[i].id==id){out=true;return true;}return true;}
 static bool allocate(void*u,Word bytes,Id&out){auto&r=*static_cast<ResourceOwner*>(u);++r.balance;++r.allocations;out=0;if(bytes!=32)return false;for(Word i=0;i<r.count;++i)if(!r.slots[i].live){r.slots[i].live=true;out=r.slots[i].id;return r.record(0x11b6f0,out,bytes);}
  auto&s=*r.storage;if(r.count<32&&bytes<=s.arena_bytes-s.arena_used){if(s.arena_used&7)return false;out=Word(0x4000000+s.arena_used);r.slots[r.count++]={out,true};s.arena_used+=bytes;++s.allocations;}return r.record(0x11b6f0,out,bytes);
 }
 static bool release(void*u,Id id){auto&r=*static_cast<ResourceOwner*>(u);--r.balance;++r.releases;for(Word i=0;i<r.count;++i)if(r.slots[i].id==id&&r.slots[i].live){r.slots[i].live=false;return r.record(0x11b728,id,0);}return false;}
 static bool error(void*u,Id message){auto&r=*static_cast<ResourceOwner*>(u);++r.errors;return message==0x4fcda8&&r.record(0x1acc20,message,0);}
};
struct Work {retained::Storage storage{};retained::SceneState scene{};alignas(16)std::uint8_t arena[2*1024*1024]{};ResourceOwner resources{};Owner owner;};
Word get(retained::Object o,Word off){Word v;std::memcpy(&v,o.data+off,4);return v;}
void world(Work&w,Writer&out){out.word(Word(w.storage.arena_used));out.span(w.storage.factory.classes,sizeof w.storage.factory.classes);out.span(w.storage.geometry_globals,sizeof w.storage.geometry_globals);out.span(w.arena,w.storage.arena_used);}
void snapshot(Work&w,retained::Object root,retained::Object button,Value source,Writer&out){
 const auto&t=w.owner.timer_state();const auto&c=w.owner.callback_state();auto&r=w.resources;const Word header[]={Word(w.owner.status()),w.owner.failed_entry(),Word(t.status),t.failed_at,Word(c.status),c.failed_at,Word(w.storage.arena_used),r.balance,r.allocations,r.releases,r.errors,r.count,r.used,Word(source),Word(source>>32)};out.span(header,sizeof header);out.span(root.data,root.bytes);out.span(button.data,button.bytes);
 for(Word i=0;i<32;++i){out.word(r.slots[i].id);out.word(r.slots[i].live?1:0);if(r.slots[i].id)out.span(w.arena+r.slots[i].id-0x4000000,32);else{const Word zero[8]{};out.span(zero,sizeof zero);}}out.span(r.trace,sizeof r.trace);
}
unsigned run(Work&w,const std::uint8_t*font,std::size_t font_bytes,const std::uint8_t*resource,std::size_t resource_bytes,const std::uint8_t*ellipsis,std::size_t ellipsis_bytes,const std::uint8_t*icons,std::size_t icons_bytes,Writer&out){
 if(!font||!font_bytes||!resource||resource_bytes!=0x4fd000-0x4c6aa0||!ellipsis||ellipsis_bytes!=4||!icons||icons_bytes!=3200)return 1;
 auto&s=w.storage;retained::Runtime runtime;if(runtime.bind(s,w.arena,sizeof w.arena,640,448)!=retained::Fault::Ok)return 2;const retained::Resource spans[]={{0x4c6aa0,resource,resource_bytes},{0x503480,ellipsis,ellipsis_bytes},{0x1b8e10,icons,icons_bytes}};const ntgui_text_draw::State cache{0,1,0,0,0,0};if(runtime.text_resources({font,font_bytes},spans,3,cache)!=retained::Fault::Ok)return 3;
 const unsigned char name[]="ApplicationShell";ntgui_bitmap_factory::Property properties[]={{8,0},{10,0},{13,640},{15,448},{0x14,0}};Word rootId=0;if(runtime.construct({0x1c2a20,0,{name,sizeof name},properties,5},rootId)!=retained::Fault::Ok)return 4;
 Word common[4]{};if(retained::construct_common(runtime,rootId,spans,3,common)!=retained::Fault::Ok)return 5;ntgui_scene::Input input;input.root=rootId;std::memcpy(input.text.bytes,resource+0x4f8870-0x4c6aa0,16);std::memcpy(input.pressed.bytes,resource+0x4f8860-0x4c6aa0,16);for(unsigned i=3;i<16;i+=4)input.pressed.bytes[i]=128;std::memcpy(input.decoration,resource+0x4f8980-0x4c6aa0,64);
 if(retained::construct_scene(runtime,input,{spans,3,0x4c6aa0},w.scene)!=retained::SceneFault::Ok||s.factory.count!=73||s.callback_count!=26||w.scene.calls!=120)return 6;
 w.resources.storage=&s;const Services api{&w.resources,ResourceOwner::live,ResourceOwner::allocate,ResourceOwner::release,ResourceOwner::error,nullptr};if(w.owner.bind(runtime,s,api)!=Status::Ok)return 7;
 const auto root=runtime.find(rootId),button=runtime.find(w.scene.construction.handles.action[0]);if(!button.id||get(button,0x4c)!=0x1c6400||!get(button,0x59c))return 8;
 const Id record=rootId+0x9d0+99*40;const Word header[]={0x31564553,1,rootId,w.scene.construction.handles.screen,button.id,record,Word(s.arena_used),12,9,11,Word(root.bytes),Word(button.bytes),32,128,0,0};out.span(header,sizeof header);world(w,out);
 const Word steps[12][8]={
  {1,0x162960,0,5,100,200,0,0},{1,0x162960,0,6,100,200,0,0},{2,0x151bd8,1,0,0,0,0,0},{1,0x162960,1,8,0x80000000,0x80000000,0,0},
  {2,0x151bd8,20,0,0,0,0,0},{3,0x14b680,20,0,0,0,0,0},{3,0x14b6a4,20,0,0,0,0,0},{1,0x162960,20,1,50,80,0,0},
  {1,0x162960,20,2,55,85,0,0},{1,0x162960,20,11,55,85,7,0},{1,0x162960,20,12,55,85,0,0},{5,0x14ee3c,20,9,0,0,0,0}};
 for(unsigned i=0;i<12;++i){const auto*step=steps[i];out.span(step,32);s.geometry_globals[10]=step[2];Value source=0xaabbccdd00000000ull;Status status=Status::Ok;
  if(step[0]==1){const Word event[]={step[3]|0x5a5a0000,0x10203040,0x55667788,0x11223344,1,step[4],step[5],0x87654321,step[6],0xaabbccdd};std::memcpy(w.arena+record-0x4000000,event,sizeof event);status=w.owner.event(button.id,record,0,0,source);}
  else if(step[0]==2)status=w.owner.advance(rootId);else if(step[0]==3)status=w.owner.execute(step[1],button.id,nullptr,0,source);
  else {const Value args[]={button.id,0};status=w.owner.execute(0x14ee3c,rootId,args,2,source);}
  if(i<11){if(status!=Status::Ok)return 10+i;}else{const Word head=get(button,0x59c),expected=get({head,w.arena+head-0x4000000,32},16);if(status!=Status::UnsupportedMethod||w.owner.failed_entry()!=expected)return 30;}
  snapshot(w,root,button,source,out);
 }
 if(w.resources.allocations!=3||w.resources.releases!=2||w.resources.balance!=1||!get(button,0xc8)||get(button,0x560)||get(button,0x564)||runtime.failure().fault!=retained::Fault::Ok||s.callback_count!=26)return 31;
 world(w,out);return out.okay?0:32;
}
}
unsigned fixture(const std::uint8_t*font,std::size_t font_bytes,const std::uint8_t*resource,std::size_t resource_bytes,const std::uint8_t*ellipsis,std::size_t ellipsis_bytes,const std::uint8_t*icons,std::size_t icons_bytes,std::uint8_t*output,std::size_t capacity,std::size_t&written) noexcept {
 if(!output)return 33;auto*raw=std::malloc(sizeof(Work));if(!raw)return 34;auto*w=::new(raw)Work{};Writer writer{output,capacity};const auto result=run(*w,font,font_bytes,resource,resource_bytes,ellipsis,ellipsis_bytes,icons,icons_bytes,writer);w->~Work();std::free(raw);if(!result)written=writer.used;return result;
}
}
