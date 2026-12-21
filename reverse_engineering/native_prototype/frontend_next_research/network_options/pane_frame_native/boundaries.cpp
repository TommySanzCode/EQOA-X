#include "frame.hpp"
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_pane_frame;
namespace {unsigned checks=0;
#define CHECK(x) do{++checks;if(!(x)){std::printf("failed %d %s\n",__LINE__,#x);return 1;}}while(0)
struct Work {alignas(16)std::uint8_t image[0x5f00]{};State state;Services api;Word calls=0,failAt=0,reenterAt=0,mutateAt=0,entry=0x1669c8;bool methodFail=false;Work();};
void put(Work&w,Word at,Word v){std::memcpy(w.image+at,&v,4);}Value value(Work&w,Word at){Value v;std::memcpy(&v,w.image+at,8);return v;}
bool method(void*u,Id klass,Word slot,Word&out){auto&w=*static_cast<Work*>(u);if(klass!=0x1c4208||w.methodFail)return false;out=slot==0x78?0x14d678:slot==0x80?0x1565f4:0;return true;}
bool invoke(void*u,Engine&,Word,Id){auto&w=*static_cast<Work*>(u);++w.calls;if(w.calls==w.mutateAt)put(w,0x4ec,2);if(w.calls==w.reenterAt)run(w.state,w.api,w.entry,{0x60000,w.image,sizeof w.image});return w.calls!=w.failAt;}
Work::Work(){api={this,method,invoke};const Word flags[]={0x5ef8,0x5ee8,0x5eec,0x5ef0,0x5ef4,0x5ed4,0x5ed8,0x5edc,0x5ee0};for(auto off:flags)put(*this,off,1);put(*this,0x5dc,1);put(*this,0x5ee4,1);}
Status run(Work&w){return eqoa::ntgui_pane_frame::run(w.state,w.api,w.entry,{0x60000,w.image,sizeof w.image});}
}
int main(){
 for(unsigned at=1;at<=10;++at){Work w;w.failAt=at;CHECK(run(w)==Status::ServiceFailure);CHECK(w.calls==at&&w.state.completed_services==at-1&&!w.state.busy&&!w.state.depth);CHECK(w.state.failed_at==(at==1?0x14d678:0x171828));CHECK(run(w)==Status::ServiceFailure&&w.calls==at);}
 for(unsigned at=1;at<=10;++at){Work w;w.reenterAt=at;CHECK(run(w)==Status::Reentrant);CHECK(w.calls==at&&w.state.completed_services==at-1&&w.state.failed_at==w.entry&&!w.state.busy&&!w.state.depth);}
 for(unsigned at=1;at<=3;++at){Work w;w.entry=0x166bac;w.failAt=at;CHECK(run(w)==Status::ServiceFailure);CHECK(w.state.failed_at==(at==1?0x1565f4:at==2?0x167e6c:0x169950)&&w.calls==at&&w.state.completed_services==at-1);CHECK(value(w,0x970)==0);}
 {Work w;w.entry=0x166bac;w.mutateAt=3;CHECK(run(w)==Status::UnsupportedBank&&w.state.failed_at==0x167bd8);CHECK(w.calls==3&&w.state.completed_services==3&&value(w,0x970)==0&&!w.state.busy&&!w.state.depth);}
 {Work w;w.mutateAt=1;CHECK(run(w)==Status::UnsupportedBank&&w.state.failed_at==0x1669c8&&w.calls==1);}
 {Work w;w.entry=0x167ba0;CHECK(run(w)==Status::Ok&&w.calls==0);CHECK(value(w,0x970)==64&&value(w,0xb50)==64&&value(w,0x1030)==64&&value(w,0xcf0)==64);}
 {Work w;w.api.method=nullptr;CHECK(run(w)==Status::MissingService&&w.state.failed_at==0x1c4280&&w.calls==0);}
 {Work w;w.api.invoke=nullptr;CHECK(run(w)==Status::MissingService&&w.state.failed_at==0x14d678&&w.calls==0);}
 {Work w;w.methodFail=true;CHECK(run(w)==Status::ServiceFailure&&w.state.failed_at==0x1c4280&&w.calls==0);}
 {Work w;w.entry=0xabcdef;CHECK(run(w)==Status::UnknownEntry&&w.calls==0&&!w.state.busy);}
 {Work w;put(w,0x4ec,2);const Word flags[]={0x5ef8,0x5ee8,0x5eec,0x5ef0,0x5ef4,0x5ed4,0x5ed8,0x5edc,0x5ee0};for(auto off:flags)put(w,off,0);CHECK(run(w)==Status::Ok&&w.calls==1);}
 {Work w;CHECK(eqoa::ntgui_pane_frame::run(w.state,w.api,w.entry,{0,w.image,sizeof w.image})==Status::InvalidOwnership);CHECK(eqoa::ntgui_pane_frame::run(w.state,w.api,w.entry,{0x60000,w.image,0x5efb})==Status::InvalidOwnership);CHECK(eqoa::ntgui_pane_frame::run(w.state,w.api,w.entry,{0x7ffff000,w.image,sizeof w.image})==Status::InvalidOwnership);CHECK(w.calls==0&&w.state.status==Status::Ok);}
 {Work w;union Shared{State state;Services api;Shared():state{}{}~Shared(){}}shared;CHECK(eqoa::ntgui_pane_frame::run(shared.state,shared.api,w.entry,{0x60000,w.image,sizeof w.image})==Status::InvalidOwnership);CHECK(eqoa::ntgui_pane_frame::run(w.state,w.api,w.entry,{0x60000,reinterpret_cast<std::uint8_t*>(&w.state),sizeof w.image})==Status::InvalidOwnership);CHECK(eqoa::ntgui_pane_frame::run(w.state,w.api,w.entry,{0x60000,reinterpret_cast<std::uint8_t*>(&w.api),sizeof w.image})==Status::InvalidOwnership);CHECK(w.state.status==Status::Ok&&w.calls==0);}
 std::printf("{\"status\":\"passed\",\"assertions\":%u}\n",checks);return 0;
}
