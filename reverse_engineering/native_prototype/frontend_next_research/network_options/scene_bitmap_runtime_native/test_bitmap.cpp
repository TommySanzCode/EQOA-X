#include "scene_owner.hpp"
#include "common_construction.hpp"
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>
#include <vector>
#include <string>
using namespace eqoa::ntgui_scene_bitmap;namespace factory=eqoa::ntgui_bitmap_factory;
static unsigned checks;
#define CHECK(x) do{++checks;if(!(x)){std::printf("FAIL line %u; runtime %u/%08x/%08x/%u\n",__LINE__,Word(runtime.failure().fault),runtime.failure().entry,runtime.failure().object,runtime.failure().component_status);return 1;}}while(0)
static std::vector<std::uint8_t>read(const char*p){std::ifstream f(p,std::ios::binary);return{std::istreambuf_iterator<char>(f),{}};}
static Word word(Object o,unsigned at){Word v;std::memcpy(&v,o.data+at,4);return v;}
struct Observation {const char*prefix=nullptr;unsigned calls=0;bool failed=false;
 static void capture(void*p,Word phase,const Storage&s)noexcept {auto&o=*static_cast<Observation*>(p);++o.calls;const auto name=std::string(o.prefix)+".common_"+std::to_string(phase)+".bin";auto*f=std::fopen(name.c_str(),"wb");if(!f){o.failed=true;return;}const Word header[]={0x31484243,1,phase,Word(s.arena_used),9,Word(s.factory.count),s.common_globals[0],s.common_globals[1],s.common_globals[2],s.common_globals[3],s.index.id,s.packets.context};
  const bool okay=std::fwrite(header,sizeof header,1,f)==1&&std::fwrite(s.factory.classes,sizeof s.factory.classes,1,f)==1&&std::fwrite(s.geometry_globals,sizeof s.geometry_globals,1,f)==1&&std::fwrite(s.index.bytes,sizeof s.index.bytes,1,f)==1&&std::fwrite(s.arena,s.arena_used,1,f)==1;if(std::fclose(f)||!okay)o.failed=true;
 }
};
int main(int argc,char**argv){
 if(argc!=6)return 2;const auto font=read(argv[1]),ellipsis=read(argv[2]),data=read(argv[3]),icons=read(argv[4]);static Storage storage;static SceneState scene;static std::uint8_t arena[2*1024*1024];Runtime runtime;
 CHECK(font.size()&&ellipsis.size()==4&&data.size()==0x4fd000-0x4c6aa0&&icons.size()==3200);CHECK(runtime.bind(storage,arena,sizeof arena,640,448)==Fault::Ok);
 const Resource spans[]={{0x4c6aa0,data.data(),data.size()},{0x503480,ellipsis.data(),ellipsis.size()},{0x1b8e10,icons.data(),icons.size()}};const eqoa::ntgui_text_draw::State cache{0,1,0,0,0,0};CHECK(runtime.text_resources({font.data(),font.size()},spans,3,cache)==Fault::Ok);
 const unsigned char title[]="ApplicationShell";factory::Property p[]={{8,0},{10,0},{13,640},{15,448},{0x14,0}};Word root=0;CHECK(runtime.construct({0x1c2a20,0,{title,sizeof title},p,5},root)==Fault::Ok);
 Word handles[4]{};CHECK(construct_common(runtime,root,spans,3,handles)==Fault::Ok&&runtime.common_bound());CHECK(storage.factory.count==9&&storage.list_count==4&&storage.callback_count==6);
 for(unsigned side=0;side<2;++side){const auto button=runtime.find(handles[side*2]),bitmap=runtime.find(handles[side*2+1]);CHECK(word(button,0x5f8)==1&&word(bitmap,0x5f8)==0);CHECK(word(bitmap,0xe90)==(side?0x1b8e10:0x1b9450)&&word(bitmap,0xe74)==4&&word(bitmap,0xea8)==2);CHECK(word(bitmap,0x91c)==0x50000007&&word(bitmap,0xb9c)==0x50000015);CHECK(word(bitmap,0x4c)==0x1c59f0&&storage.factory.classes[8].words[0x100/4]==0x14d7c4);}
 eqoa::ntgui_scene::Input input;input.root=root;std::memcpy(input.text.bytes,data.data()+0x4f8870-0x4c6aa0,16);std::memcpy(input.pressed.bytes,data.data()+0x4f8860-0x4c6aa0,16);for(unsigned i=3;i<16;i+=4)input.pressed.bytes[i]=128;std::memcpy(input.decoration,data.data()+0x4f8980-0x4c6aa0,64);
 Observation observation{argv[5]};runtime.observe_common(&observation,Observation::capture);
 const auto result=construct_scene(runtime,input,{spans,3,0x4c6aa0},scene);CHECK(result==SceneFault::Ok&&scene.calls==120&&scene.events[119].completed==1);CHECK(storage.factory.count==73&&storage.list_count==48&&storage.callback_count==26);CHECK(!observation.failed&&observation.calls==2);
 for(unsigned side=0;side<2;++side){const auto button=runtime.find(handles[side*2]),bitmap=runtime.find(handles[side*2+1]);CHECK(word(button,0x5f8)==0&&word(button,0x618)==0&&word(bitmap,0x618)==0);CHECK(word(runtime.find(word(button,0x910)),0x618)==0&&word(runtime.find(word(button,0x914)),0x618)==0);}
 CHECK(storage.property_calls==6&&storage.property_allocations==6&&storage.property_releases==6&&!storage.property_rollbacks&&!storage.property_depth);std::printf("owned string allocations %u; released %u\n",storage.string_count,storage.strings_released);CHECK(storage.string_count==24);
 auto*out=std::fopen(argv[5],"wb");CHECK(out);const Word header[]={Word(result),scene.failed_entry,scene.calls,Word(storage.factory.count),storage.list_count,storage.string_count,scene.property_count};CHECK(std::fwrite(header,1,sizeof header,out)==sizeof header);CHECK(std::fwrite(scene.events,sizeof(SceneEvent),scene.calls,out)==scene.calls);CHECK(std::fwrite(scene.property_trace,sizeof(eqoa::ntgui_scene::Property),scene.property_count,out)==scene.property_count);CHECK(std::fclose(out)==0);
 std::printf("%u actual bitmap/common-helper assertions; complete120-request construction; rendering/input still pending\n",checks);return 0;
}
