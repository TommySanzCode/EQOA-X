#include "callbacks.hpp"
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_scene_events;
namespace {
unsigned checks=0;
#define CHECK(x)do{++checks;if(!(x)){std::printf("FAIL line%u: %s\n",__LINE__,#x);return 1;}}while(0)
struct Fixture {
 alignas(8) Word image[16]{};Region regions[1]{{0x60000,reinterpret_cast<std::uint8_t*>(image),sizeof image}};World world{regions,1};CallbackState state;CallbackServices api{this,live,call};bool live_node=true,release_current=false,reenter=false,recursive=false,fail=false;Word calls=0;
 Fixture(){state.budget=64;image[4]=0x700010;}
 CallbackStatus run(Id head=0x60000){return invoke(state,world,api,head,0x123456789abcdef0ull,0x87654321fedcba98ull);}
 static bool live(void*u,Id id,bool&out){auto&f=*static_cast<Fixture*>(u);if(f.reenter){f.reenter=false;f.run();}out=id==0x60000&&f.live_node;return true;}
 static bool call(void*u,Id fn,Value widget,Value userdata,Value payload){auto&f=*static_cast<Fixture*>(u);++f.calls;if(fn!=0x700010||widget!=0x123456789abcdef0ull||userdata||payload!=0x87654321fedcba98ull)return false;if(f.recursive)return f.run()==CallbackStatus::Ok;if(f.release_current)f.live_node=false;if(f.fail){f.image[0]=0x60020;return false;}return true;}
};
}
int main(){
 {Fixture f;CHECK(f.run()==CallbackStatus::Ok);CHECK(f.calls==1&&f.state.depth==0&&f.state.budget==63);}
 {Fixture f;f.api={};f.state.budget=0;CHECK(f.run(0)==CallbackStatus::Ok&&f.state.budget==0);}
 {Fixture f;f.api.live=nullptr;CHECK(f.run()==CallbackStatus::MissingService);CHECK(f.state.failed_at==0x60000&&f.calls==0);}
 {Fixture f;f.api.call=nullptr;CHECK(f.run()==CallbackStatus::MissingService);CHECK(f.state.failed_at==0x700010);}
 {Fixture f;f.api.call=nullptr;f.image[4]=0;CHECK(f.run()==CallbackStatus::Ok&&f.calls==0);}
 {Fixture f;f.fail=true;CHECK(f.run()==CallbackStatus::ServiceFailure);CHECK(f.image[0]==0x60020&&f.state.failed_at==0x700010&&f.calls==1);const auto budget=f.state.budget;CHECK(f.run()==CallbackStatus::ServiceFailure&&f.state.budget==budget&&f.calls==1);}
 {Fixture f;f.release_current=true;CHECK(f.run()==CallbackStatus::ReleasedReference);CHECK(!f.live_node&&f.calls==1&&f.state.failed_at==0x60000);}
 {Fixture f;f.live_node=false;CHECK(f.run()==CallbackStatus::ReleasedReference&&f.calls==0);}
 {Fixture f;f.reenter=true;CHECK(f.run()==CallbackStatus::Reentrant);CHECK(f.calls==0&&f.state.depth==0);}
 {Fixture f;f.recursive=true;CHECK(f.run()==CallbackStatus::DepthExceeded);CHECK(f.calls==16&&f.state.depth==0&&f.state.failed_at==0x151524);}
 {Fixture f;f.state.budget=3;f.image[0]=0x60000;f.image[4]=0;CHECK(f.run()==CallbackStatus::BudgetExceeded);CHECK(f.state.budget==0&&f.state.depth==0);}
 {Fixture f;f.regions[0].bytes=16;CHECK(f.run()==CallbackStatus::UnmappedField);CHECK(f.state.failed_at==0x60010&&f.calls==0);}
 {Fixture f;f.regions[0].data=reinterpret_cast<std::uint8_t*>(&f.state);CHECK(f.run()==CallbackStatus::InvalidOwnership);CHECK(f.state.status==CallbackStatus::Ok);}
 {Fixture f;f.world.count=129;CHECK(f.run()==CallbackStatus::InvalidOwnership);}
 {Fixture f;f.world.regions=nullptr;CHECK(f.run()==CallbackStatus::InvalidOwnership);}
 {Fixture f;f.state.depth=17;CHECK(f.run()==CallbackStatus::InvalidOwnership);CHECK(f.state.failed_at==0x151524);}
 std::printf("%u canonical callback boundary assertions passed\n",checks);return 0;
}
