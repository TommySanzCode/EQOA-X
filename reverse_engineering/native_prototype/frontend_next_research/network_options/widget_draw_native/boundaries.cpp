#include "draw.hpp"
#include <cassert>
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_widget_draw;
namespace {
constexpr Word obj=0x60000;
struct Work {
 alignas(8)Word image[0x1000/4]{},globals[11]{},klass[84]{};
 Region regions[3]={{obj,reinterpret_cast<std::uint8_t*>(image),sizeof image},{0x502f00,reinterpret_cast<std::uint8_t*>(globals),sizeof globals},{0x1c28b0,reinterpret_cast<std::uint8_t*>(klass),sizeof klass}};
 World world{regions,3};State state{};Services api{};unsigned calls=0;bool reenter=false,nest=false;
 Work(){image[0x4c/4]=0x1c28b0;klass[0x74/4]=0x14d5bc;klass[0x78/4]=0x14d678;image[0x858/4]=1;image[0x868/4]=1;image[0x9c/4]=17;globals[5]=448;globals[6]=123;globals[7]=456;api={this,invoke,callbacks};}
 static bool invoke(void*u,Engine&e,Word entry,Id o,const Value*,std::size_t n){auto&w=*static_cast<Work*>(u);++w.calls;assert(!n);if(w.reenter){assert(run(w.state,w.world,w.api,0x14d678,o)==Status::Reentrant);return true;}if(w.nest){w.nest=false;return e.execute(0x14fd98,o);}assert(entry==0x150054||entry==0x171828);return false;}
 static bool callbacks(void*u,Engine&,Id head,Id o,Word p){auto&w=*static_cast<Work*>(u);++w.calls;assert(head==0x70000&&o==obj&&p==2);return false;}
};
}
int main(){
 unsigned checks=0;
 {Work w;assert(run(w.state,w.world,w.api,0x14fcfc,obj)==Status::ServiceFailure);++checks;assert(w.state.failed_at==0x150054&&w.calls==1);++checks;assert(w.image[0x4ec/4]==1&&w.image[0xa0/4]==17);++checks;assert(w.globals[6]==0&&w.globals[7]==29184);++checks;assert(w.image[0x85c/4]==123&&w.image[0x860/4]==456);++checks;assert(run(w.state,w.world,w.api,0x14d678,obj)==Status::ServiceFailure&&w.calls==1);++checks;}
 {Work w;w.image[0x5b4/4]=1;assert(run(w.state,w.world,w.api,0x14d5bc,obj)==Status::ServiceFailure&&w.state.failed_at==0x171828);++checks;assert(w.image[0x4ec/4]==0&&w.image[0xa0/4]==0);++checks;}
 {Work w;w.image[0x570/4]=0x70000;assert(run(w.state,w.world,w.api,0x14d5bc,obj)==Status::ServiceFailure&&w.state.failed_at==0x151524);++checks;assert(w.image[0x4ec/4]==0&&w.calls==1);++checks;}
 {Work w;w.image[0x858/4]=0;assert(run(w.state,w.world,w.api,0x14fcfc,obj)==Status::Ok);++checks;assert(w.globals[6]==123&&w.globals[7]==456&&w.calls==0);++checks;}
 {Work w;w.api.invoke=nullptr;assert(run(w.state,w.world,w.api,0x14fcfc,obj)==Status::MissingService&&w.state.failed_at==0x150054);++checks;}
 {Work w;w.image[0x570/4]=0x70000;w.api.callbacks=nullptr;assert(run(w.state,w.world,w.api,0x14d5bc,obj)==Status::MissingService&&w.state.failed_at==0x151524);++checks;}
 {Work w;w.image[0x4ec/4]=2;assert(run(w.state,w.world,w.api,0x1507ec,obj)==Status::UnsupportedBank&&w.state.failed_at==0x1507ec);++checks;assert(w.globals[6]==123&&w.image[0x85c/4]==0);++checks;}
 {Work w;w.reenter=true;assert(run(w.state,w.world,w.api,0x14fcfc,obj)==Status::Reentrant&&w.state.failed_at==0x14d678);++checks;assert(!w.state.busy&&w.state.depth==0&&w.state.completed_services==0);++checks;}
 {Work w;w.nest=true;assert(run(w.state,w.world,w.api,0x14fcfc,obj)==Status::Ok);++checks;assert(w.calls==1&&w.image[0x4ec/4]==0&&w.state.depth==0);++checks;}
 {Work w;w.regions[1].data=w.regions[0].data;assert(run(w.state,w.world,w.api,0x14fcfc,obj)==Status::InvalidOwnership&&w.calls==0);++checks;}
 {Work w;w.regions[1].address=obj;assert(run(w.state,w.world,w.api,0x14fcfc,obj)==Status::InvalidOwnership&&w.calls==0);++checks;}
 {Work w;assert(run(w.state,w.world,w.api,0x1234,obj)==Status::UnknownEntry&&w.state.failed_at==0x1234);++checks;}
 {Work w;w.regions[0].bytes=0x98;assert(run(w.state,w.world,w.api,0x14d678,obj)==Status::UnmappedField&&w.state.failed_at==obj+0x98);++checks;}
 std::printf("%u draw boundary assertions passed\n",checks);return 0;
}
