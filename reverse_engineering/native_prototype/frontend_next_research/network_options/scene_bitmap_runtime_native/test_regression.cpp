#include "runtime.hpp"
#include <cstdio>
#include <cstring>
#include <fstream>
#include <vector>
#include <iterator>
using namespace eqoa::ntgui_scene_bitmap;
namespace factory=eqoa::ntgui_bitmap_factory;
static unsigned checks=0;
#define CHECK(x) do{++checks;if(!(x)){std::printf("FAIL line %d\n",__LINE__);return 1;}}while(0)
static Word get(Object o,unsigned off){Word v=0;std::memcpy(&v,o.data+off,4);return v;}
int main(int argc,char**argv){
 if(argc!=3)return 2;std::ifstream fontFile(argv[1],std::ios::binary),resourceFile(argv[2],std::ios::binary);
 const std::vector<std::uint8_t> font{std::istreambuf_iterator<char>(fontFile),{}},ellipsis{std::istreambuf_iterator<char>(resourceFile),{}};
 CHECK(!font.empty()&&ellipsis.size()==4);
 static Storage storage;static std::uint8_t arena[2*1024*1024];Runtime runtime;
 CHECK(runtime.bind(storage,arena,sizeof(arena),640,448)==Fault::Ok);
 const Resource resource{0x503480,ellipsis.data(),ellipsis.size()};const eqoa::ntgui_text_draw::State cache{0,1,0,0,0,0};
 {Resource invalid{0x4000000,ellipsis.data(),ellipsis.size()};CHECK(runtime.text_resources({font.data(),font.size()},&invalid,1,cache)==Fault::InvalidStorage);invalid.id=0x3ffffff;CHECK(runtime.text_resources({font.data(),font.size()},&invalid,1,cache)==Fault::InvalidStorage);invalid.id=0x3000000;CHECK(runtime.text_resources({font.data(),font.size()},&invalid,1,cache)==Fault::InvalidStorage);invalid.id=0x3000000+207;CHECK(runtime.text_resources({font.data(),font.size()},&invalid,1,cache)==Fault::InvalidStorage);CHECK(storage.factory.count==0&&storage.arena_used==0&&runtime.failure().fault==Fault::Ok);}
 CHECK(runtime.text_resources({font.data(),font.size()},&resource,1,cache)==Fault::Ok);
 static const std::uint8_t name[]="Network Settings";
 factory::Property props[]={{8,0},{10,75},{13,640},{15,298},{0x14,0}};
 factory::Request request{0x1c2d08,0,{name,sizeof(name)},props,5};Word shell=0;
 CHECK(runtime.construct(request,shell)==Fault::Ok);CHECK(shell==0x4000000);
 const auto image=runtime.find(shell);CHECK(image.bytes==0x8e0&&get(image,0x4c)==0x1c2d08);
 CHECK(get(image,0x5a0)==0&&get(image,0x5a4)==75*16&&get(image,0x5ac)==640*16&&get(image,0x5b0)==298*16);
 CHECK(get(image,0x828)==0&&get(image,0x82c)==75*16);CHECK(get(image,0x830)==0&&get(image,0x834)==75*16&&get(image,0x838)==640*16&&get(image,0x83c)==(75+298)*16);
 CHECK(get(image,0x858)==1&&get(image,0x854)==0&&get(image,0x848)==shell+0x840&&get(image,0x84c)==shell+0x840);
 CHECK(storage.core_guard==1&&storage.core_table[0]==0&&storage.core_table[16384]==0x3f7fffff);
 CHECK(storage.resource_calls==1&&storage.packet_allocations==1&&storage.index.id==0x3000000);
 CHECK(storage.allocations==1&&storage.factory.count==1&&storage.methods==2&&storage.hooks==4);
 // A second Shell shares the original global resource/index owners.
 Word second=0;CHECK(runtime.construct(request,second)==Fault::Ok);CHECK(second!=shell&&storage.resource_calls==1&&storage.packet_allocations==1);
 // A real Button creates its actual private Pane and Label, duplicating body
 // and original ellipsis bytes and measuring with the selected original PF.
 request={0x1c6400,0,{name,sizeof(name)},nullptr,0};Word button=0xabcdef01;
 const auto buttonStatus=runtime.construct(request,button);CHECK(buttonStatus==Fault::Ok);CHECK(button!=0xabcdef01);
 CHECK(storage.factory.count==5&&storage.allocations==5&&storage.packet_allocations==1);
 const auto& objects=storage.factory.objects;CHECK(get(objects[2],0x4c)==0x1c6400&&get(objects[3],0x4c)==0x1c7478&&get(objects[4],0x4c)==0x1c37d8);
 CHECK(get(objects[2],0x910)==objects[3].id&&get(objects[2],0x914)==objects[4].id);CHECK(get(objects[3],0x50)==0&&get(objects[4],0x50)==0);
 CHECK(storage.string_count==2&&storage.strings[0].live&&storage.strings[1].live);
 CHECK(get(objects[4],0x924)==storage.strings[0].image.id&&get(objects[4],0x928)==storage.strings[1].image.id);
 CHECK(std::strcmp(reinterpret_cast<char*>(storage.strings[0].image.data),reinterpret_cast<const char*>(name))==0&&std::memcmp(storage.strings[1].image.data,ellipsis.data(),4)==0);
 CHECK(std::strcmp(reinterpret_cast<char*>(objects[4].data+0x938),reinterpret_cast<const char*>(font.data()+0x10))==0&&get(objects[4],0x934)==0&&get(objects[4],0x930)>0);
 // Missing text resource produces an exact retained prefix; no invented text.
 {static Storage missingStorage;static std::uint8_t missingArena[65536];Runtime missing;CHECK(missing.bind(missingStorage,missingArena,sizeof(missingArena),640,448)==Fault::Ok);Word result=0xabcdef01;
  CHECK(missing.construct(request,result)==Fault::MissingTextResource);CHECK(result==0xabcdef01&&missingStorage.factory.count==3&&missingStorage.string_count==1);CHECK(missing.failure().entry==0x16f7b8&&missing.failure().object==0x503480);
  const auto count=missingStorage.factory.count,used=missingStorage.arena_used;CHECK(missing.construct(request,result)==Fault::MissingTextResource);CHECK(count==missingStorage.factory.count&&used==missingStorage.arena_used);}
 {static Storage emptyStorage;std::uint8_t tiny[16];Runtime limited;CHECK(limited.bind(emptyStorage,tiny,sizeof(tiny),640,448)==Fault::Ok);Word exhausted=0xabcdef01;
  CHECK(limited.construct(request,exhausted)==Fault::AllocationExhausted);CHECK(exhausted==0&&emptyStorage.factory.count==0&&emptyStorage.core_guard==1);CHECK(limited.failure().entry==0x4fcc08);}
 {static Storage parentStorage;static std::uint8_t parentArena[65536];Runtime parented;CHECK(parented.bind(parentStorage,parentArena,sizeof(parentArena),640,448)==Fault::Ok);
  CHECK(parented.text_resources({font.data(),font.size()},&resource,1,cache)==Fault::Ok);
  request={0x1c2d08,0,{name,sizeof(name)},props,5};Word parent=0;CHECK(parented.construct(request,parent)==Fault::Ok);request.parent=parent;Word child=0xabcdef01;
  CHECK(parented.construct(request,child)==Fault::Ok);CHECK(parented.failure().fault==Fault::Ok&&child==parentStorage.factory.objects[1].id);CHECK(child!=0xabcdef01&&parentStorage.factory.count==2);
  CHECK(get(parentStorage.factory.objects[1],0x50)==parent&&get(parentStorage.factory.objects[0],0x854)==1);
  const auto p=parentStorage.factory.objects[0],c=parentStorage.factory.objects[1],node=parentStorage.list_nodes[0];CHECK(parentStorage.list_count==1&&node.bytes==32);
  CHECK(get(p,0x848)==node.id&&get(p,0x84c)==node.id&&get(node,0)==1&&get(node,8)==parent+0x840&&get(node,12)==parent+0x840&&get(node,16)==c.id);
  CHECK(get(c,0x810)==get(p,0x828)&&get(c,0x814)==get(p,0x82c)&&get(c,0x818)==get(p,0x830)&&get(c,0x81c)==get(p,0x834)&&get(c,0x820)==get(p,0x838)&&get(c,0x824)==get(p,0x83c));
  CHECK(get(c,0x828)==0&&get(c,0x82c)==150*16&&get(c,0x834)==150*16&&get(c,0x83c)==373*16&&get(c,0x98)==2);
  CHECK(get(c,0xa8)==1&&get(c,0xb8)==0&&get(c,0xbc)==75*16&&get(c,0xc0)==640*16&&get(c,0xc4)==373*16);
  request.class_id=0x1c7478;Word pane=0xabcdef01;CHECK(parented.construct(request,pane)==Fault::Ok);CHECK(parented.failure().fault==Fault::Ok&&pane==parentStorage.factory.objects[2].id);CHECK(pane!=0xabcdef01&&parentStorage.list_count==2&&get(p,0x854)==2);
  request.class_id=0x1c6400;Word parentButton=0;CHECK(parented.construct(request,parentButton)==Fault::Ok);CHECK(parentStorage.factory.count==6&&parentStorage.list_count==3&&get(p,0x854)==3);
  const auto parentButtonImage=parented.find(parentButton),privatePane=parented.find(get(parentButtonImage,0x910));CHECK(privatePane.id&&std::memcmp(parentButtonImage.data+0xb8,privatePane.data+0xb8,16)==0);
  CHECK(get(parentButtonImage,0x50)==parent&&parentStorage.string_count==2&&parentStorage.packet_allocations==1);
  const auto used=parentStorage.arena_used;CHECK(parented.execute(0x1565f4,pane,nullptr,0)==Fault::UnsupportedMethod&&parentStorage.arena_used==used&&parentStorage.list_count==3);}
 std::printf("%u retained construction/ownership assertions passed\n",checks);return 0;
}
