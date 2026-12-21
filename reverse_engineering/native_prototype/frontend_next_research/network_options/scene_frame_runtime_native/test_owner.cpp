#include "owner.hpp"
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_scene_frame;
static unsigned checks;
#define CHECK(x) do{++checks;if(!(x)){std::printf("FAIL line%d\n",__LINE__);return 1;}}while(0)
static Word get(retained::Object o,unsigned off){Word v;std::memcpy(&v,o.data+off,4);return v;}
int main(){
 static retained::Storage storage;static std::uint8_t arena[2*1024*1024];retained::Runtime runtime;Owner owner;
 CHECK(owner.activate(1)==Status::InvalidBinding);CHECK(owner.bind(runtime,storage,1,0)==Status::InvalidBinding);
 CHECK(runtime.bind(storage,arena,sizeof arena,640,448)==retained::Fault::Ok);
 const unsigned char name[]="ApplicationShell";eqoa::ntgui_bitmap_factory::Property p[]={{8,0},{10,0},{13,640},{15,448},{0x14,0}};Word root=0;
 CHECK(runtime.construct({0x1c2a20,0,{name,sizeof name},p,5},root)==retained::Fault::Ok);
 CHECK(owner.bind(runtime,storage,0x123456,0)==Status::InvalidBinding);CHECK(owner.bind(runtime,storage,root,2)==Status::InvalidBinding);
 CHECK(runtime.execute(0x14cfb8,root,nullptr,0)==retained::Fault::Ok);
 CHECK(owner.bind(runtime,storage,root,0)==Status::Ok);CHECK(owner.bind(runtime,storage,root,0)==Status::AlreadyBound);
 const auto image=runtime.find(root);const Word before=get(image,0x19a0);
 CHECK(owner.activate(1)==Status::Ok);CHECK(get(image,0xa4)==1&&get(image,0x19a0)==before+1);
 CHECK(owner.activate(0x100000000ull)==Status::Ok);CHECK(get(image,0x19a0)==before+1);
 CHECK(owner.activate(0)==Status::Ok);CHECK(!get(image,0xa4)&&get(image,0x19a0)==before+2);
 CHECK(owner.frame_state().completed_services==2&&owner.geometry_state().status==eqoa::ntgui_live_geometry::Status::Ok);
 CHECK(owner.process(root)==Status::RuntimeFailure);CHECK(runtime.failure().fault==retained::Fault::UnsupportedMethod);
 const auto first=runtime.failure().entry;CHECK(first!=0&&owner.frame_state().failed_at==first);
 CHECK(owner.activate(1)==Status::RuntimeFailure);CHECK(!get(image,0xa4)&&runtime.failure().entry==first);
 std::printf("%u retained frame owner assertions; unsupported normal method %08x remains explicit\n",checks,first);return 0;
}
