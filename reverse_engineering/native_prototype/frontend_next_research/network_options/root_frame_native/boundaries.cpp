#include "frame.hpp"
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_root_frame;
namespace {
Word checks=0;
#define CHECK(x) do{++checks;if(!(x)){std::printf("FAIL line%d\n",__LINE__);return 1;}}while(0)
struct Fixture {
 Word image[0x3000/4]{},methods[2]{0x700010,0x700020};Region regions[2]{};World world{};State state{};Services api{this,invoke,callbacks};Word calls=0,action=0;
 Fixture(){regions[0]={0x60000,reinterpret_cast<std::uint8_t*>(image),sizeof image};regions[1]={0x1c2d7c,reinterpret_cast<std::uint8_t*>(methods),8};world={regions,2};put(0x9b4,0x609b4);put(0x9b8,0x609b4);put(0xa4,1);}
 Word get(unsigned at){return image[at/4];}void put(unsigned at,Word v){image[at/4]=v;}
 void node(){put(0x9b4,0x62800);put(0x9b8,0x62800);put(0x2800,0x609b4);put(0x2804,0x609b4);put(0x2808,0x62000);put(0x20ac,1);}
 Status go(Word entry=0x14f3d0){return run(state,world,api,entry,0x60000);}
 static bool invoke(void*u,Word entry,Id,const Word*,std::size_t){auto&f=*static_cast<Fixture*>(u);++f.calls;if(f.action==1){f.put(0x998,123);return false;}if(f.action==2)f.go();if(f.action==3&&entry==0x11b728)return false;return true;}
 static bool callbacks(void*u,Id,Id,const Word(&)[3]){auto&f=*static_cast<Fixture*>(u);++f.calls;f.put(0x99c,456);return f.action!=4;}
};
}
int main(){
 {Fixture f;CHECK(f.go()==Status::Ok);CHECK(f.calls==2&&!f.state.busy);}
 {Fixture f;f.world.count=0;CHECK(f.go()==Status::InvalidOwnership);CHECK(f.state.status==Status::Ok);}
 {Fixture f;f.regions[1].address=0x60004;CHECK(f.go()==Status::InvalidOwnership);}
 {Fixture f;f.regions[1].data=reinterpret_cast<std::uint8_t*>(&f.state);CHECK(f.go()==Status::InvalidOwnership);CHECK(f.state.status==Status::Ok);}
 {Fixture f;f.regions[1].data=reinterpret_cast<std::uint8_t*>(f.image+4);CHECK(f.go()==Status::InvalidOwnership);}
 {Fixture f;CHECK(f.go(0xbad)==Status::UnknownEntry);CHECK(f.state.failed_at==0xbad&&!f.calls);}
 {Fixture f;f.api.invoke=nullptr;CHECK(f.go()==Status::MissingService);CHECK(f.state.failed_at==0x14f668);}
 {Fixture f;f.action=1;CHECK(f.go()==Status::ServiceFailure);CHECK(f.state.failed_at==0x14f668&&f.get(0x998)==123);CHECK(f.go()==Status::ServiceFailure&&f.calls==1);}
 {Fixture f;f.action=2;CHECK(f.go()==Status::Reentrant);CHECK(!f.state.busy&&f.calls==1);}
 {Fixture f;f.put(0x990,1);f.put(0x994,2);f.put(0x4ec,2);CHECK(f.go()==Status::UnsupportedBank);CHECK(f.get(0x994)==1&&f.state.failed_at==0x14f3d0);}
 {Fixture f;f.put(0x980,1);f.put(0x4ec,2);CHECK(f.go()==Status::UnsupportedBank);CHECK(f.state.failed_at==0x171828&&!f.get(0x990));}
 {Fixture f;f.put(0x9b0,0x78000);f.action=4;CHECK(f.go()==Status::ServiceFailure);CHECK(f.state.failed_at==0x151524&&f.get(0x99c)==456&&f.calls==3);}
 {Fixture f;f.methods[0]=0;CHECK(f.go()==Status::MissingService);CHECK(f.state.failed_at==0);}
 {Fixture f;f.regions[1].address=0x1c2e7c;CHECK(f.go()==Status::UnmappedField);CHECK(f.state.failed_at==0x1c2d7c);}
 {Fixture f;f.node();CHECK(f.go(0x14f5b4)==Status::Ok);CHECK(f.get(0x20b0)==1&&!f.calls);CHECK(f.go(0x14f5b4)==Status::Ok);CHECK(f.calls==2&&f.get(0x9b4)==0x609b4&&f.get(0x9b8)==0x609b4);}
 {Fixture f;f.node();f.put(0x20b0,1);f.action=3;CHECK(f.go(0x14f5b4)==Status::ServiceFailure);CHECK(f.state.failed_at==0x11b728&&f.calls==1);CHECK(f.get(0x9b4)==0x609b4&&f.get(0x9b8)==0x609b4);}
 {Fixture f;f.node();f.put(0x20ac,0);f.put(0x2800,0x62800);CHECK(f.go(0x14f5b4)==Status::TraversalLimit);CHECK(f.state.failed_at==0x14f5b4);}
 std::printf("passed %u native boundary assertions\n",checks);return 0;
}
