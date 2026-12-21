#include "runtime.hpp"
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>
#include <vector>
using namespace eqoa::ntgui_scene_bitmap;namespace factory=eqoa::ntgui_bitmap_factory;
static unsigned checks;
#define CHECK(x) do{++checks;if(!(x)){std::printf("FAIL line %u\n",__LINE__);return 1;}}while(0)
static Word word(Object o,unsigned at){Word v;std::memcpy(&v,o.data+at,4);return v;}
static std::vector<std::uint8_t> read(const char* path){std::ifstream f(path,std::ios::binary);return{std::istreambuf_iterator<char>(f),{}};}
static Fault setup(Runtime&r,Storage&s,std::uint8_t*arena,std::size_t bytes,const std::vector<std::uint8_t>&font,const std::vector<std::uint8_t>&ellipsis,Word&root,Word&shell,Word&button,Word&bitmap){
 static const unsigned char empty[]={0};static Resource resources[2];resources[0]={0x503480,ellipsis.data(),ellipsis.size()};resources[1]={0x6000000,empty,1};
 const eqoa::ntgui_text_draw::State cache{0,1,0,0,0,0};auto status=r.bind(s,arena,bytes,640,448);if(status!=Fault::Ok)return status;
 if((status=r.text_resources({font.data(),font.size()},resources,2,cache))!=Fault::Ok)return status;
 const unsigned char name[]="Boundary";factory::Property p[]={{13,640},{15,448},{0x14,0}};
 if((status=r.construct({0x1c2a20,0,{name,sizeof name},p,3},root))!=Fault::Ok)return status;
 if((status=r.construct({0x1c2d08,root,{name,sizeof name},p,3},shell))!=Fault::Ok)return status;
 if((status=r.construct({0x1c6400,shell,{name,sizeof name},nullptr,0},button))!=Fault::Ok)return status;return r.construct({0x1c59f0,shell,{name,sizeof name},nullptr,0},bitmap);
}
int main(int argc,char**argv){
 if(argc!=3)return 2;const auto font=read(argv[1]),ellipsis=read(argv[2]);static Storage storage;static unsigned char arena[2*1024*1024];Runtime r;Word root=0,shell=0,button=0,bitmap=0;
 CHECK(setup(r,storage,arena,sizeof arena,font,ellipsis,root,shell,button,bitmap)==Fault::Ok);const auto used=storage.arena_used;
 Word result=0xabcdef01;CHECK(r.register_event(shell,0xc2,0x1234,0xfedcba9876543210ull,result)==Fault::Ok&&result==1);CHECK(word(r.find(shell),0x620)==0x4000000+used);
 CHECK(word(storage.callback_objects[0],8)==0x76543210&&word(storage.callback_objects[0],12)==0xfedcba98);
 const auto registered=storage.arena_used;CHECK(r.register_event(button,0x7fffffff,1,0,result)==Fault::Ok&&result==0&&storage.arena_used==registered);
 CHECK(r.bind_help(button,0x6000000)==Fault::Ok&&storage.arena_used==registered&&storage.registrations==1);
 factory::Property p{0x11,1};std::uint64_t value=0x1122334455667788ull;
 CHECK(r.properties(bitmap,&p,1,value)==Fault::UnsupportedMethod);CHECK(r.failure().entry==0x15dbfc&&value==0x1122334455667788ull);
 CHECK(storage.property_calls==1&&storage.property_allocations==1&&storage.property_releases==1&&storage.property_depth==0&&storage.property_rollbacks==1);
 const auto failed=r.failure();result=0xabcdef01;CHECK(r.register_event(shell,6,1,0,result)==failed.fault&&result==0xabcdef01&&storage.arena_used==registered);
 CHECK(r.properties(shell,&p,1,value)==failed.fault&&storage.property_calls==1&&storage.property_allocations==1&&storage.property_releases==1);
 CHECK(r.failure().entry==failed.entry&&r.failure().object==failed.object);
 // The second owner has precisely one callback allocation left, established
 // from the identical real construction above; no bound controls are changed.
 static Storage limited;static unsigned char limited_arena[2*1024*1024];Runtime l;Word lr=0,ls=0,lb=0,lm=0;
 CHECK(setup(l,limited,limited_arena,used+32,font,ellipsis,lr,ls,lb,lm)==Fault::Ok&&limited.arena_used==used);
 CHECK(l.register_event(lb,6,1,0,result)==Fault::Ok&&result==1&&word(l.find(lb),0x578)!=0);
 CHECK(l.register_event(lb,6,2,0,result)==Fault::Ok&&result==1&&word(l.find(lb),0x578)==0);
 CHECK(limited.callback_count==1&&limited.registrations==2&&limited.arena_used==used+32&&l.failure().fault==Fault::Ok);
 std::printf("%u owner boundary assertions passed\n",checks);return 0;
}
