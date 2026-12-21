#include "scene_owner.hpp"
#include <cstdio>
#include <cstring>
#include <fstream>
#include <vector>
#include <iterator>
using namespace eqoa::ntgui_scene_bitmap;namespace factory=eqoa::ntgui_bitmap_factory;
static unsigned checks=0;
#define CHECK(x) do{++checks;if(!(x)){std::printf("FAIL line %d\n",__LINE__);return 1;}}while(0)
static Word get(Object o,unsigned off){Word v;std::memcpy(&v,o.data+off,4);return v;}
static std::vector<unsigned char> read(const char*name){std::ifstream f(name,std::ios::binary);return{std::istreambuf_iterator<char>(f),{}};}
int main(int argc,char**argv){
 if(argc!=5)return 2;const auto font=read(argv[1]),ellipsis=read(argv[2]),data=read(argv[3]);CHECK(!font.empty()&&ellipsis.size()==4&&data.size()==0x4fd000-0x4c6aa0);
 static Storage storage;static unsigned char arena[2*1024*1024];Runtime runtime;CHECK(runtime.bind(storage,arena,sizeof arena,640,448)==Fault::Ok);
 const Resource resources[]={{0x4c6aa0,data.data(),data.size()},{0x503480,ellipsis.data(),ellipsis.size()}};const eqoa::ntgui_text_draw::State cache{0,1,0,0,0,0};CHECK(runtime.text_resources({font.data(),font.size()},resources,2,cache)==Fault::Ok);
 const unsigned char name[]="ApplicationShell";factory::Property properties[]={{8,0},{10,0},{13,640},{15,448},{0x14,0}};factory::Request request{0x1c2a20,0,{name,sizeof name},properties,5};Word root=0;CHECK(runtime.construct(request,root)==Fault::Ok);
 eqoa::ntgui_scene::Input input;input.root=root;std::memcpy(input.text.bytes,data.data()+0x4f8870-0x4c6aa0,16);std::memcpy(input.pressed.bytes,data.data()+0x4f8860-0x4c6aa0,16);for(unsigned n=3;n<16;n+=4)input.pressed.bytes[n]=128;std::memcpy(input.decoration,data.data()+0x4f8980-0x4c6aa0,64);
 const SceneResources dictionary{resources,2,0x4c6aa0};static SceneState state;const auto status=construct_scene(runtime,input,dictionary,state);
 std::printf("scene status %u entry %08x calls %u objects %zu links %u strings %u; runtime %u/%08x/%08x/%u\n",Word(status),state.failed_entry,state.calls,storage.factory.count,storage.list_count,storage.string_count,Word(runtime.failure().fault),runtime.failure().entry,runtime.failure().object,runtime.failure().component_status);
 for(Word n=0;n<state.calls;++n){const auto&e=state.events[n];std::printf("%03u op %u id %08x a %08x b %08x c %08x result %08x complete %u\n",n,e.operation,e.id,e.a,e.b,e.c,e.result,e.completed);}
 auto*out=std::fopen(argv[4],"wb");CHECK(out);Word header[]={Word(status),state.failed_entry,state.calls,Word(storage.factory.count),storage.list_count,storage.string_count,state.property_count};CHECK(std::fwrite(header,1,sizeof header,out)==sizeof header);CHECK(std::fwrite(state.events,sizeof(SceneEvent),state.calls,out)==state.calls);CHECK(std::fwrite(state.property_trace,sizeof(eqoa::ntgui_scene::Property),state.property_count,out)==state.property_count);std::fclose(out);
 CHECK(status==SceneFault::UnsupportedService&&state.failed_entry==0x137358&&runtime.failure().fault==Fault::Ok);
 CHECK(storage.factory.count==65&&storage.list_count==44&&storage.string_count==20);
 CHECK(state.calls==120&&state.events[state.calls-1].operation==Word(eqoa::ntgui_scene::Operation::HideCommonHelpers)&&state.events[state.calls-1].completed==0);
 CHECK(storage.property_calls==4&&storage.property_allocations==4&&storage.property_releases==4&&storage.property_depth==0&&storage.property_rollbacks==0);
 CHECK(storage.callback_count==20&&storage.registrations==20);
 CHECK(storage.factory.classes[5].words[0xc8/4]==0x14fe0c);
 for(unsigned row=0;row<4;++row){
  const auto shell=runtime.find(state.construction.handles.label_shell[row]),button=runtime.find(state.construction.handles.action[row]);CHECK(get(shell,0x5f8)==0);
  auto callback=[&](Word id){for(Word i=0;i<storage.callback_count;++i)if(storage.callback_objects[i].id==id)return storage.callback_objects[i];return Object{};};
  const auto click=callback(get(button,0x59c)),enter=callback(get(button,0x578)),leave=callback(get(button,0x57c));
  CHECK(click.id&&get(click,16)==0x136e68&&get(click,8)==row);CHECK(enter.id&&get(enter,16)==0x10dab0&&get(enter,0)!=0);CHECK(leave.id&&get(leave,16)==0x10db28&&get(leave,0)!=0);
  CHECK(get(callback(get(enter,0)),16)==0x136d68&&get(callback(get(leave,0)),16)==0x136d30);
 }
 const auto screen=runtime.find(state.construction.handles.screen);CHECK(screen.id&&get(screen,0x50)==root&&get(screen,0xa4)==0);
 const auto title=runtime.find(state.construction.handles.title),label=runtime.find(get(title,0x914));CHECK(label.id&&get(label,0x924)==storage.strings[0].image.id);CHECK(std::strcmp(reinterpret_cast<const char*>(storage.strings[0].image.data),"Network Settings")==0);
 const auto count=state.calls;const auto used=storage.arena_used;CHECK(construct_scene(runtime,input,dictionary,state)==status&&state.calls==count&&storage.arena_used==used);
 {static SceneState overflow;overflow.property_count=1537;CHECK(construct_scene(runtime,input,dictionary,overflow)==SceneFault::TraceExhausted);CHECK(overflow.calls==0&&storage.arena_used==used);}
 {static SceneState invalid;const Resource bad{0x4c6aa0,reinterpret_cast<const unsigned char*>(&invalid),16};const SceneResources alias{&bad,1,0x4c6aa0};CHECK(construct_scene(runtime,input,alias,invalid)==SceneFault::InvalidInput);CHECK(invalid.calls==0&&invalid.fault==SceneFault::Ok&&storage.arena_used==used);}
 {static SceneState invalid;const Resource bad{0x4c6aa0,reinterpret_cast<const unsigned char*>(UINTPTR_MAX-8),16};const SceneResources wrapping{&bad,1,0x4c6aa0};CHECK(construct_scene(runtime,input,wrapping,invalid)==SceneFault::InvalidInput);CHECK(invalid.calls==0&&invalid.fault==SceneFault::Ok);}
 std::printf("%u real scene prefix assertions passed\n",checks);return 0;
}
