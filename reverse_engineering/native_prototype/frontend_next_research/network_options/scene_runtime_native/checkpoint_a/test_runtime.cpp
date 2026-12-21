#include "runtime.hpp"
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_runtime;
namespace factory=eqoa::ntgui_factory;
static unsigned checks=0;
#define CHECK(x) do{++checks;if(!(x)){std::printf("FAIL line %d\n",__LINE__);return 1;}}while(0)
static Word get(Object o,unsigned off){Word v=0;std::memcpy(&v,o.data+off,4);return v;}
int main(){
 static Storage storage;static std::uint8_t arena[2*1024*1024];Runtime runtime;
 CHECK(runtime.bind(storage,arena,sizeof(arena),640,448)==Fault::Ok);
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
 // A real Button creates its actual private Pane, then retains the allocated
 // Label at the first unresolved Label prehook. It cannot report a completed UI.
 request={0x1c6400,0,{name,sizeof(name)},nullptr,0};Word button=0xabcdef01;
 CHECK(runtime.construct(request,button)==Fault::UnsupportedHook);CHECK(button==0xabcdef01);
 const auto failure=runtime.failure();CHECK(failure.entry==0x154428&&failure.object!=0&&failure.fault==Fault::UnsupportedHook);
 CHECK(storage.factory.count==5&&storage.allocations==5&&storage.packet_allocations==1);
 const auto& objects=storage.factory.objects;CHECK(get(objects[2],0x4c)==0x1c6400&&get(objects[3],0x4c)==0x1c7478&&get(objects[4],0x4c)==0x1c37d8);
 CHECK(get(objects[2],0x910)==objects[3].id&&get(objects[2],0x914)==0);CHECK(get(objects[3],0x50)==0&&get(objects[4],0x50)==0);
 const auto count=storage.factory.count,used=storage.arena_used;CHECK(runtime.construct(request,button)==Fault::UnsupportedHook);CHECK(count==storage.factory.count&&used==storage.arena_used);
 {static Storage emptyStorage;std::uint8_t tiny[16];Runtime limited;CHECK(limited.bind(emptyStorage,tiny,sizeof(tiny),640,448)==Fault::Ok);Word exhausted=0xabcdef01;
  CHECK(limited.construct(request,exhausted)==Fault::AllocationExhausted);CHECK(exhausted==0&&emptyStorage.factory.count==0&&emptyStorage.core_guard==1);CHECK(limited.failure().entry==0x4fcc08);}
 {static Storage parentStorage;static std::uint8_t parentArena[16384];Runtime parented;CHECK(parented.bind(parentStorage,parentArena,sizeof(parentArena),640,448)==Fault::Ok);
  request={0x1c2d08,0,{name,sizeof(name)},props,5};Word parent=0;CHECK(parented.construct(request,parent)==Fault::Ok);request.parent=parent;Word child=0xabcdef01;
  CHECK(parented.construct(request,child)==Fault::UnsupportedMethod);CHECK(parented.failure().entry==0x150bf0&&parented.failure().object==parent);CHECK(child==0xabcdef01&&parentStorage.factory.count==2);
  CHECK(get(parentStorage.factory.objects[1],0x50)==parent&&get(parentStorage.factory.objects[0],0x854)==0);}
 std::printf("%u retained construction/ownership assertions passed\n",checks);return 0;
}
