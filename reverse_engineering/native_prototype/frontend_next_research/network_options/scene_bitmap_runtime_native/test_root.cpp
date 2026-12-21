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
 const std::vector<std::uint8_t> font{std::istreambuf_iterator<char>(fontFile),{}},ellipsis{std::istreambuf_iterator<char>(resourceFile),{}};CHECK(!font.empty()&&ellipsis.size()==4);
 static Storage storage;static std::uint8_t arena[2*1024*1024];Runtime runtime;CHECK(runtime.bind(storage,arena,sizeof arena,640,448)==Fault::Ok);
 Resource resource{0x503480,ellipsis.data(),ellipsis.size()};const eqoa::ntgui_text_draw::State cache{0,1,0,0,0,0};CHECK(runtime.text_resources({font.data(),font.size()},&resource,1,cache)==Fault::Ok);
 static const unsigned char name[]="Network Settings";factory::Property props[]={{8,0},{10,0},{13,640},{15,448},{0x14,0}};
 factory::Request request{0x1c2a20,0,{name,sizeof name},props,5};Word root=0xabcdef01;
 auto status=runtime.construct(request,root);if(status!=Fault::Ok){const auto&f=runtime.failure();std::printf("root failure %u entry %08x object %08x component %u\n",Word(f.fault),f.entry,f.object,f.component_status);}CHECK(status==Fault::Ok);
 auto image=runtime.find(root);CHECK(root==0x4000000&&image.bytes==0x19c0&&get(image,0x4c)==0x1c2a20);
 CHECK(storage.factory.count==1&&storage.allocations==1&&storage.resource_calls==1&&storage.packet_allocations==1);
 CHECK(get(image,0x990)==1&&get(image,0x994)==2&&get(image,0x9b4)==root+0x9b4&&get(image,0x9b8)==root+0x9b4&&get(image,0x9bc)==0);
 CHECK(get(image,0x9a8)==0&&get(image,0x9ac)==0&&get(image,0x9b0)==0&&get(image,0x19b4)==0);
 CHECK(get(image,0x8e0)==0x10000003&&get(image,0x8ec)==0x50000003&&get(image,0x920)==0x60000000&&std::memcmp(image.data+0x8e0,image.data+0x930,80)==0);
 CHECK(get(image,0x5ac)==640*16&&get(image,0x5b0)==448*16);
 request.class_id=0x1c2d08;request.parent=root;Word child=0xabcdef01;status=runtime.construct(request,child);
 if(status!=Fault::Ok){const auto&f=runtime.failure();std::printf("child failure %u entry %08x object %08x component %u; objects %zu lists %u\n",Word(f.fault),f.entry,f.object,f.component_status,storage.factory.count,storage.list_count);}CHECK(status==Fault::Ok);
 CHECK(child!=0xabcdef01&&storage.factory.count==2&&storage.list_count==1&&get(runtime.find(child),0x50)==root);
 CHECK(get(image,0x854)==1&&storage.index.id==0x3000000&&storage.packet_allocations==1);
 request.class_id=0x1c6400;Word button=0xabcdef01;status=runtime.construct(request,button);
 if(status!=Fault::Ok){const auto&f=runtime.failure();std::printf("button failure %u entry %08x object %08x component %u\n",Word(f.fault),f.entry,f.object,f.component_status);}CHECK(status==Fault::Ok);
 CHECK(storage.factory.count==5&&storage.list_count==2&&storage.string_count==2);CHECK(get(runtime.find(button),0x50)==root&&get(image,0x854)==2);
 std::printf("%u ApplicationShell integration assertions passed\n",checks);return 0;
}
