#include "events.hpp"
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_core_events;
namespace {
unsigned checks=0;
#define CHECK(x) do {++checks;if(!(x)){std::printf("failed line %u: %s\n",__LINE__,#x);return 1;}}while(0)
struct Fixture {
 alignas(8) std::uint8_t image[0x1000]{};Word parent=0x14e434,hit=0x700110;Region regions[3];World world;Services api;State state;Result result{0x123456789abcdef0ull};
 Word calls=0,fail=0;bool reenter=false;Value hitResult=1;Value lastDelay=0;
 Fixture():regions{{0x60000,image,sizeof image},{0x1c42c4,reinterpret_cast<std::uint8_t*>(&parent),4},{0x680d8,reinterpret_cast<std::uint8_t*>(&hit),4}},world{regions,3},api{this,invoke,callback}{put(0x4c,0x68000);put(0x60c,3);put(0x980,5);put(0x994,7);put(0x998,11);}
 void put(Word off,Word v){std::memcpy(image+off,&v,4);}Word get(Word off){Word v;std::memcpy(&v,image+off,4);return v;}
 Status run(Word entry=0x162960){return eqoa::ntgui_core_events::run(state,world,api,entry,0x60000,0x60980,0,0,result);}
 static bool invoke(void*u,Word entry,Value,const Value*args,std::size_t,Value&r){auto&f=*static_cast<Fixture*>(u);++f.calls;
  if(f.reenter){f.reenter=false;f.run();}
  if(f.calls==f.fail)return false;
  if(entry==0x14cfe4)r=0x62000;else if(entry==0x14ef48){f.lastDelay=args[0];r=0x70000+f.calls*32;}else if(entry==0x700110||entry==0x700130)r=f.hitResult;else if(entry==0x14efd0)r=0;else return false;return true;
 }
 static bool callback(void*u,Id,Id,const Word*,std::size_t){auto&f=*static_cast<Fixture*>(u);return ++f.calls!=f.fail;}
};
}
int main(){
 {Fixture f;CHECK(f.run()==Status::Ok);CHECK(f.calls==2&&f.lastDelay==0);CHECK(f.result.value==1&&f.get(0x91c)==1&&f.get(0x920)==1);CHECK(f.get(0x560)==0x70040);}
 {Fixture f;f.put(0x980,12);f.api={};CHECK(f.run(0x14e434)==Status::Ok);CHECK(f.result.value==0&&f.get(0x4f0)==12);}
 {Fixture f;f.put(0x980,1);f.api={};CHECK(f.run(0x14e434)==Status::Ok);CHECK(f.get(0x4f4)==7&&f.get(0x4f8)==11);CHECK(f.get(0x4fc)==0&&f.get(0x500)==0);}
 {Fixture f;f.put(0x980,1);f.put(0x594,0x71000);f.api.callbacks=nullptr;CHECK(f.run()==Status::MissingService);CHECK(f.state.failed_at==0x151524&&f.get(0x4f0)==1);CHECK(f.get(0x4f4)==0&&f.result.value==0x123456789abcdef0ull);}
 {Fixture f;f.api.invoke=nullptr;CHECK(f.run()==Status::MissingService);CHECK(f.state.failed_at==0x14cfe4&&f.get(0x4f0)==5);}
 for(Word failure=1;failure<=9;++failure){Fixture f;f.put(0xc8,0x123);f.put(0x560,0x456);f.put(0x600,1);f.put(0x608,1);f.put(0x564,4);f.put(0x588,0x71000);f.fail=failure;
  CHECK(f.run()==Status::ServiceFailure);CHECK(f.calls==failure&&f.state.completed_services==failure-1);CHECK(f.result.value==0x123456789abcdef0ull&&f.get(0x91c)==0);CHECK(f.get(0xc8)==(failure>4?0x70080:0x123));CHECK(f.get(0x564)==(failure>4?2:4));const auto at=f.state.failed_at;f.fail=0;CHECK(f.run()==Status::ServiceFailure&&f.calls==failure&&f.state.failed_at==at);
 }
 {Fixture f;f.put(0x600,1);f.put(0x608,1);f.put(0x60c,0);f.put(0x564,4);CHECK(f.run()==Status::OriginalDivideByZero);CHECK(f.state.failed_at==0x14e5b4&&f.calls==2&&f.state.completed_services==2);CHECK(f.get(0xc8)==0x70040&&f.get(0x564)==4&&f.get(0x560)==0);CHECK(f.result.value==0x123456789abcdef0ull);}
 {Fixture f;f.reenter=true;CHECK(f.run()==Status::Reentrant);CHECK(f.calls==1&&f.state.completed_services==0&&!f.state.busy);CHECK(f.result.value==0x123456789abcdef0ull);}
 {Fixture f;f.parent=0;CHECK(f.run()==Status::MissingService);CHECK(f.state.failed_at==0&&f.get(0x4f0)==0);}
 {Fixture f;f.parent=0x700130;f.hitResult=0x100000000ull;f.put(0x980,8);CHECK(f.run()==Status::Ok);CHECK(f.result.value==0x100000000ull&&f.get(0x91c)==0&&f.get(0x920)==1);}
 {Fixture f;f.put(0x980,8);f.hit=0;CHECK(f.run()==Status::MissingService);CHECK(f.state.failed_at==0&&f.calls==2);CHECK(f.get(0xc8)==0&&f.get(0x4f4)==7&&f.get(0x4f8)==11);}
 {Fixture f;f.put(0x980,11);f.api={};CHECK(f.run()==Status::Ok);CHECK(f.result.value==1&&f.get(0x4f4)==0);}
 {Fixture f;f.put(0x200,1);f.regions[0].bytes=0x4f4;CHECK(eqoa::ntgui_core_events::run(f.state,f.world,f.api,0x14e434,0x60000,0x60200,0,0,f.result)==Status::UnmappedField);CHECK(f.state.failed_at==0x60594&&f.get(0x4f0)==1);}
 {Fixture f;CHECK(f.run(0x111111)==Status::UnknownEntry);CHECK(f.state.failed_at==0x111111&&f.get(0x4f0)==0);}
 {Fixture f;f.regions[1].data=f.image;CHECK(f.run()==Status::InvalidOwnership);CHECK(f.state.status==Status::Ok&&f.get(0x4f0)==0);}
 {Fixture f;f.regions[1].address=0x60800;CHECK(f.run()==Status::InvalidOwnership);CHECK(f.state.status==Status::Ok);}
 {Fixture f;f.regions[0].address=0x80000000;CHECK(f.run()==Status::InvalidOwnership);}
 {Fixture f;f.regions[0].bytes=1048577;CHECK(f.run()==Status::InvalidOwnership);}
 {Fixture f;f.world.count=129;CHECK(f.run()==Status::InvalidOwnership);}
 {Fixture f;f.world.regions=nullptr;CHECK(f.run()==Status::InvalidOwnership);}
 {Fixture f;f.regions[0].data=reinterpret_cast<std::uint8_t*>(&f.result);f.regions[0].bytes=sizeof f.result;CHECK(f.run()==Status::InvalidOwnership);CHECK(f.result.value==0x123456789abcdef0ull);}
 std::printf("%u native boundary assertions passed\n",checks);return 0;
}
