#include "geometry.hpp"
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_live_geometry;
static unsigned checks=0;
#define CHECK(x) do{++checks;if(!(x)){std::printf("FAIL line %d\n",__LINE__);return 1;}}while(0)
struct Fixture {
 alignas(16)std::uint8_t bytes[0x4000]{};Region region{0x10000,bytes,sizeof(bytes)};World world{&region,1};Services services;State state;Result result{0xabcdef01};
 void put(unsigned off,Word v){std::memcpy(bytes+off,&v,4);}Word get(unsigned off){Word v;std::memcpy(&v,bytes+off,4);return v;}
 Status run(Word e=0x14e194,Word a=1,Word b=2){return eqoa::ntgui_live_geometry::run(state,world,services,e,0x10000,a,b,result);}
};
static bool no(void*,Id,Id,Id){return false;}
static bool reenter(void* p,Id,Id,Id){auto& f=*static_cast<Fixture*>(p);return f.run()==Status::Reentrant;}
static bool insert_failure(void*,Id,Id,Word&){return false;}
int main(){
 {Fixture f;f.world.count=0;CHECK(f.run()==Status::InvalidOwnership);CHECK(f.state.status==Status::Ok&&f.result.value==0xabcdef01);}
 {Fixture f;f.region.address=0xfffffffcu;CHECK(f.run()==Status::InvalidOwnership);CHECK(f.get(0x5a0)==0);}
 {Fixture f;Region regions[]={f.region,f.region};f.world={regions,2};CHECK(f.run()==Status::InvalidOwnership);}
 {Fixture f;Region regions[]={f.region,{0x20000,f.bytes+16,16}};f.world={regions,2};CHECK(f.run()==Status::InvalidOwnership);}
 {Fixture f;auto&r=*reinterpret_cast<Result*>(f.bytes+16);CHECK(run(f.state,f.world,f.services,0x14e194,0x10000,1,2,r)==Status::InvalidOwnership);CHECK(f.get(0x5a0)==0);}
 {Fixture f;CHECK(f.run(0)==Status::UnknownEntry);CHECK(!f.state.busy&&f.result.value==0xabcdef01);CHECK(f.run()==Status::UnknownEntry);CHECK(f.get(0x5a0)==0);}
 {Fixture f;f.put(0x50,0x11000);f.put(0x104c,0x12000);f.put(0x20d4,0x700000);CHECK(f.run()==Status::MissingService);CHECK(f.get(0x5a0)==1&&f.get(0x5a4)==2&&f.get(0x98)==2);CHECK(f.result.value==0xabcdef01&&!f.state.busy);}
 {Fixture f;f.put(0x50,0x11000);f.put(0x104c,0x12000);f.put(0x20d4,0x700000);f.services.parent_notify=no;CHECK(f.run()==Status::ServiceFailure);CHECK(f.get(0x98)==2&&!f.state.busy);}
 {Fixture f;f.put(0x50,0x11000);f.put(0x104c,0x12000);f.put(0x20d4,0x700000);f.services={&f,reenter};CHECK(f.run()==Status::Reentrant);CHECK(!f.state.busy&&f.result.value==0xabcdef01);}
 {Fixture f;f.put(0x50,0x10000);CHECK(f.run(0x14cfe4)==Status::TraversalLimit);CHECK(f.get(0x54)==0&&f.result.value==0xabcdef01);}
 {Fixture f;f.put(0x4c,0x12000);f.put(0x2000,0x12000);CHECK(f.run(0x14b164,0x13000)==Status::TraversalLimit);}
 {Fixture f;f.put(0xfd0,0xffffffff);CHECK(f.run(0x151ee8)==Status::InvalidQueue);CHECK(f.get(0x10)==0&&f.get(0xfd0)==0xffffffff);}
 {Fixture f;f.put(0xfcc,100);CHECK(f.run(0x151ee8)==Status::InvalidQueue);CHECK(f.get(0xfd0)==0);}
 {Fixture f;f.put(0xfd0,100);f.put(0xfcc,0xffffffff);CHECK(f.run(0x151ee8)==Status::Ok);CHECK(f.result.value==0&&f.get(0xfd0)==100);}
 {Fixture f;f.put(0x50,0xfefefefe);CHECK(f.run(0x14e194,0,0)==Status::Ok);CHECK(f.get(0x98)==0);}
 {Fixture f;f.put(0x5ac,0xffffffff);f.put(0x5b0,0xffffffff);CHECK(f.run(0x14e218,0xffffffff,0xffffffff)==Status::Ok);CHECK(f.get(0x5ac)==0xffffffff&&f.get(0x98)==0);}
 {Fixture f;CHECK(f.run(0x14e390,0)==Status::Ok);CHECK(f.get(0x98)==2&&f.result.value==0);}
 {Fixture f;f.put(0x50,0x70000);CHECK(f.run()==Status::UnmappedField);CHECK(f.get(0x5a0)==1&&f.get(0x98)==2);}
 {Fixture f;CHECK(f.run(0x150bf0,0x11000)==Status::MissingService);CHECK(f.result.value==0xabcdef01);}
 {Fixture f;f.services.list_insert=insert_failure;CHECK(f.run(0x150bf0,0x11000)==Status::ServiceFailure);CHECK(!f.state.busy&&f.get(0x854)==0);}
 {Fixture f;f.put(0x4c,0x12000);CHECK(f.run(0x150c98,0x11000)==Status::MissingMethod);}
 {Fixture f;f.put(0x4c,0x12000);f.put(0x2120,0x700000);CHECK(f.run(0x150c98,0x11000)==Status::MissingService);}
 {Fixture f;f.put(0x4c,0x12000);CHECK(f.run(0x14d208)==Status::Ok);CHECK(f.run(0x14d160)==Status::Ok);}
 {Fixture f;f.put(0x854,0);f.put(0x848,0xffffffff);CHECK(f.run(0x150ae4)==Status::Ok);}
 std::printf("%u ownership/error/source-boundary assertions passed\n",checks);return 0;
}
