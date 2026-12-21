#include "pump.hpp"
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_scene_pump;
namespace {
unsigned checks=0;
#define CHECK(x)do{++checks;if(!(x)){std::printf("FAIL line%u: %s\n",__LINE__,#x);return 1;}}while(0)
struct Fixture {
 alignas(8)Word image[0x6000/4]{};Word core[84]{},composite[84]{},app[84]{},globals[11]{};Region regions[5];World world;State state;Services api;Word timer_calls=0,invokes=0,callback_calls=0,mode=0;
 Fixture():regions{{0x60000,reinterpret_cast<std::uint8_t*>(image),sizeof image},{0x1c28b0,reinterpret_cast<std::uint8_t*>(core),sizeof core},{0x1c2bb0,reinterpret_cast<std::uint8_t*>(composite),sizeof composite},{0x1c2a20,reinterpret_cast<std::uint8_t*>(app),sizeof app},{0x502ed4,reinterpret_cast<std::uint8_t*>(globals),sizeof globals}},world{regions,5},api{this,timers,invoke,callbacks,nullptr}{globals[0]=0x1c2a20;globals[5]=0x1c2bb0;core[0xbc/4]=0x14e434;composite[0]=0x1c28b0;app[0]=0x1c2bb0;app[0xbc/4]=0x150d78;put(0x4c,0x1c2a20);put(0x5f8,1);put(0x5ac,640);put(0x5b0,448);put(0x848,0x60840);put(0x84c,0x60840);}
 Word get(Word off){return image[off/4];}void put(Word off,Word v){image[off/4]=v;}
 void event(Word type,Id widget=0){put(0x9d0,type);put(0x9d0+32,widget);put(0x19a0,1);put(0x199c,1);}
 Status run(){return pump(state,world,api,0x60000);}
 static bool timers(void*u,Id root){auto&f=*static_cast<Fixture*>(u);++f.timer_calls;if(root!=0x60000)return false;if(f.mode==1)return false;if(f.mode==2)f.put(0x5f8,0);if(f.mode==3)f.run();if(f.mode==4)f.put(0x1998,100);return true;}
 static bool invoke(void*u,Word entry,Id object,const Value*,std::size_t,Value&out){auto&f=*static_cast<Fixture*>(u);++f.invokes;if(entry==0x14efd0&&f.mode==5){f.put(0x9d0+32,0x64000);}else if(entry!=0x14c648&&entry!=0x14e434)return false;if(object!=0x60000)return false;out=1;return true;}
 static bool callbacks(void*u,Id head,Id object,Value payload){auto&f=*static_cast<Fixture*>(u);++f.callback_calls;return head==0x65000&&object==0x63000&&payload==0;}
};
}
int main(){
 {Fixture f;CHECK(f.run()==Status::Ok&&f.timer_calls==1&&f.state.popped==0);}
 {Fixture f;f.put(0x9c0,1);f.mode=1;CHECK(f.run()==Status::ServiceFailure);CHECK(f.state.failed_at==0x151bd8&&f.get(0x998)==1&&f.get(0x19a0)==1&&f.state.popped==0);}
 {Fixture f;f.event(1);f.mode=2;CHECK(f.run()==Status::Ok);CHECK(f.get(0x19a0)==1&&f.invokes==1&&f.state.popped==0);}
 {Fixture f;f.mode=3;CHECK(f.run()==Status::Reentrant);CHECK(f.state.failed_at==0x14f668&&!f.state.busy&&f.timer_calls==1);}
 {Fixture f;f.event(1);f.mode=4;CHECK(f.run()==Status::InvalidQueue);CHECK(f.state.failed_at==0x151c9c&&f.state.popped==0);}
 {Fixture f;f.event(15,0x63000);f.put(0x30c8,0x1234);f.put(0x40c8,0x5678);f.mode=5;CHECK(f.run()==Status::Ok);CHECK(f.get(0x30c8)==0x1234&&f.get(0x40c8)==0&&f.get(0x19a0)==0&&f.state.popped==1);}
 {Fixture f;f.event(14,0x63000);f.put(0x3578,0x65000);CHECK(f.run()==Status::Ok&&f.callback_calls==1&&f.state.popped==1);}
 {Fixture f;f.event(14,0x63000);f.put(0x3578,0x65000);f.api.callbacks=nullptr;CHECK(f.run()==Status::MissingService);CHECK(f.state.failed_at==0x151524&&f.state.popped==1&&f.get(0x19a0)==0);}
 {Fixture f;f.event(0);CHECK(f.run()==Status::Ok&&f.state.popped==1&&f.invokes==0);}
 {Fixture f;f.event(1);CHECK(f.run()==Status::Ok);CHECK(f.state.popped==1&&f.invokes==2&&f.get(0x1998)==1);}
 {Fixture f;f.api.timers=nullptr;CHECK(f.run()==Status::MissingService&&f.state.failed_at==0x151bd8);}
 {Fixture f;f.put(0x19a0,101);CHECK(f.run()==Status::InvalidQueue);CHECK(f.state.failed_at==0x14f7ac&&f.timer_calls==0);}
 {Fixture f;f.event(1);f.put(0x84c,0x65000);f.put(0x5000,1);f.put(0x500c,0x60840);f.put(0x5010,0x63000);f.put(0x304c,0x1c28b0);f.put(0x30a4,1);f.put(0x35f8,1);f.put(0x30a8,1);f.put(0x3610,0x3ffff);CHECK(f.run()==Status::MissingService);CHECK(f.state.failed_at==0x151110&&f.state.popped==1);}
 {Fixture f;f.regions[1].data=reinterpret_cast<std::uint8_t*>(&f.state);CHECK(f.run()==Status::InvalidOwnership);CHECK(f.state.status==Status::Ok&&f.timer_calls==0);}
 {Fixture f;f.world.count=129;CHECK(f.run()==Status::InvalidOwnership);}
 {Fixture f;f.regions[1].address=0x60004;CHECK(f.run()==Status::InvalidOwnership);}
 std::printf("%u canonical pump boundary assertions passed\n",checks);return 0;
}
