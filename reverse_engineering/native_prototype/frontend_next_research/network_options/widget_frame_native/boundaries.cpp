#include "frame.hpp"
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_widget_frame;
namespace {
Word checks=0;
#define CHECK(x) do{++checks;if(!(x)){std::printf("failed line%d\n",__LINE__);return 1;}}while(0)
struct Fixture {
 Word image[0x1000/4]{},globals[2]{};Region regions[3]{};World world{};State state{};Services services{};Word calls=0;unsigned action=0;
 Fixture(){regions[0]={0x60000,reinterpret_cast<std::uint8_t*>(image),sizeof image};regions[1]={0x502ee8,reinterpret_cast<std::uint8_t*>(globals),4};regions[2]={0x502f28,reinterpret_cast<std::uint8_t*>(globals+1),4};world={regions,3};services={this,callback};put(0x4c,0x60c00);}
 void put(unsigned off,Word x){image[off/4]=x;}
 Word get(unsigned off){return image[off/4];}
 static bool callback(void*u,Engine&e,Word entry,Id object,const Value*,std::size_t){auto&f=*static_cast<Fixture*>(u);++f.calls;
  switch(f.action){case 1:f.put(0x90,123);return false;case 2:run(f.state,f.world,f.services,0x14c900,object);return true;case 3:return e.execute(0x14c778,object);case 4:return e.execute(0xbad,object);case 5:f.put(0x4c,0x60d50);return true;default:return entry!=0xbad;}
 }
 Status go(Word entry=0x14c778){return run(state,world,services,entry,0x60000);}
};
}
int main(){
 {Fixture f;CHECK(f.go()==Status::Ok);CHECK(!f.calls&&!f.state.busy&&!f.state.depth);}
 {Fixture f;f.world.count=0;CHECK(f.go()==Status::InvalidOwnership);CHECK(f.state.status==Status::Ok);}
 {Fixture f;f.regions[1].address=0x60004;CHECK(f.go()==Status::InvalidOwnership);}
 {Fixture f;f.regions[1].data=reinterpret_cast<std::uint8_t*>(&f.state);CHECK(f.go()==Status::InvalidOwnership);CHECK(f.state.status==Status::Ok);}
 {Fixture f;f.regions[0].address=0x60002;CHECK(f.go()==Status::InvalidOwnership);}
 {Fixture f;f.regions[0].bytes=1048577;CHECK(f.go()==Status::InvalidOwnership);}
 {Fixture f;f.regions[1].data=reinterpret_cast<std::uint8_t*>(f.image+4);CHECK(f.go()==Status::InvalidOwnership);}
 {Fixture f;CHECK(f.go(0xbad)==Status::UnknownEntry);CHECK(f.state.failed_at==0xbad&&!f.calls);CHECK(f.go()==Status::UnknownEntry);}
 {Fixture f;f.put(0x4c,0x70000);CHECK(f.go()==Status::UnmappedField);CHECK(f.state.failed_at==0x70118);}
 {Fixture f;f.put(0xa4,1);f.services.invoke=nullptr;CHECK(f.go(0x14cfb8)==Status::MissingService);CHECK(f.get(0xa4)==0&&f.state.failed_at==0x152360);}
 {Fixture f;f.put(0xc00+0x10c,0x700000);f.action=1;CHECK(f.go()==Status::ServiceFailure);CHECK(f.get(0x90)==123&&f.state.failed_at==0x700000&&!f.state.completed_services);CHECK(f.go()==Status::ServiceFailure&&f.calls==1);}
 {Fixture f;f.put(0xc00+0x118,0x700000);f.put(0x538,1);f.action=2;CHECK(f.go()==Status::Reentrant);CHECK(!f.state.busy&&!f.state.depth&&f.calls==1);}
 {Fixture f;f.put(0xc00+0x74,0x700000);f.action=3;CHECK(f.go()==Status::TraversalLimit);CHECK(!f.state.busy&&!f.state.depth&&f.calls==64);}
 {Fixture f;f.put(0xc00+0x74,0x700000);f.action=4;CHECK(f.go()==Status::UnknownEntry);CHECK(f.state.failed_at==0xbad&&!f.state.depth);}
 {Fixture f;f.put(0xac,1);f.put(0xb4,1);CHECK(f.go()==Status::Ok);CHECK(f.get(0xb0)==1&&!f.calls);CHECK(f.go()==Status::Ok);CHECK(f.calls==1);}
 {Fixture f;f.put(0xc00+0x80,0x700000);f.put(0x98,2);f.action=5;CHECK(f.go()==Status::Ok);CHECK(f.get(0x4c)==0x60d50&&f.calls==1);}
 {Fixture f;f.put(0x854,1);f.put(0x848,0x60a00);f.put(0xa00+8,0x60a00);CHECK(f.go(0x150054)==Status::TraversalLimit);CHECK(f.state.failed_at==0x150054&&f.calls==1);}
 {Fixture f;f.put(0x854,1);f.put(0x848,0x60a00);f.put(0xa00,1);f.put(0xa00+16,0x60000);f.put(0xa4,1);f.put(0xa8,1);f.put(0xa00+8,0x60840);f.globals[0]=0x70000;f.put(0xc00,0x60c00);CHECK(f.go(0x150054)==Status::TraversalLimit);CHECK(f.state.failed_at==0x14b164);}
 std::printf("passed %u native boundary assertions\n",checks);return 0;
}
