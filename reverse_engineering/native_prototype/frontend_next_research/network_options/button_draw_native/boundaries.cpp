#include "draw.hpp"
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_button_draw;
namespace {
unsigned checks=0;
#define CHECK(x) do{++checks;if(!(x)){std::printf("failed %d %s\n",__LINE__,#x);return 1;}}while(0)
struct Work {alignas(16)std::uint8_t image[0xa30]{};State state;Scratch scratch;Services api;unsigned calls=0,fail=0,reenter=0;bool methodFail=false;Work();};
template<class T>void put(Work&w,Word off,T v){std::memcpy(w.image+off,&v,sizeof v);}template<class T>T get(Work&w,Word off){T v;std::memcpy(&v,w.image+off,sizeof v);return v;}
bool called(Work&w){++w.calls;if(w.reenter==w.calls)run(w.state,w.scratch,w.api,{0x60000,w.image,sizeof w.image});return w.calls!=w.fail;}
bool method(void*u,Id klass,Word slot,Word&out){auto&w=*static_cast<Work*>(u);if(klass!=0x1c4208||slot!=0x78||w.methodFail)return false;out=0x14d678;return true;}
bool props(void*u,Id,const Property*,std::size_t){return called(*static_cast<Work*>(u));}
bool invoke(void*u,Word,Id){return called(*static_cast<Work*>(u));}
Work::Work(){api={this,method,props,invoke};put<Word>(*this,0x910,0x61000);put<Word>(*this,0x914,0x62000);put<Word>(*this,0x920,1);put<std::int64_t>(*this,0x928,0);put<std::int64_t>(*this,0x930,1000);put<std::int64_t>(*this,0x938,8);put<std::int64_t>(*this,0x940,0);}
Status run(Work&w){return eqoa::ntgui_button_draw::run(w.state,w.scratch,w.api,{0x60000,w.image,sizeof w.image});}
}
int main(){
 for(unsigned at=1;at<=5;++at){Work w;w.fail=at;CHECK(run(w)==Status::ServiceFailure);CHECK(w.calls==at&&w.state.completed_services==at-1&&!w.state.busy);CHECK(w.state.failed_at==(at<=2?0x14c93c:at==3?0x14d678:0x14c778));CHECK(get<std::int64_t>(w,0x928)==125&&get<std::int64_t>(w,0x940)==8192);CHECK(run(w)==Status::ServiceFailure&&w.calls==at);}
 for(unsigned at=1;at<=5;++at){Work w;w.reenter=at;CHECK(run(w)==Status::Reentrant);CHECK(w.calls==at&&w.state.completed_services==at-1&&w.state.failed_at==0x1621bc&&!w.state.busy);}
 {Work w;w.api.properties=nullptr;CHECK(run(w)==Status::MissingService&&w.state.failed_at==0x14c93c);CHECK(get<std::int64_t>(w,0x928)==125&&w.calls==0);}
 {Work w;w.api.method=nullptr;CHECK(run(w)==Status::MissingService&&w.state.failed_at==0x1c4280&&w.calls==2);}
 {Work w;w.api.invoke=nullptr;CHECK(run(w)==Status::MissingService&&w.state.failed_at==0x14d678&&w.calls==2);}
 {Work w;w.methodFail=true;CHECK(run(w)==Status::ServiceFailure&&w.state.failed_at==0x1c4280&&w.calls==2);}
 for(unsigned field=0;field<4;++field){Work w;const std::int64_t invalid[]={-1,0,0,65537};put<std::int64_t>(w,0x928+8*field,invalid[field]);CHECK(run(w)==Status::UnsupportedDescriptor&&w.calls==0&&!w.state.busy);}
 {Work w;put<Word>(w,0x920,0);std::memset(w.image+0x928,0xff,32);CHECK(run(w)==Status::Ok&&w.calls==3&&w.state.completed_services==3);}
 {Work w;put<std::int64_t>(w,0x928,1000);CHECK(run(w)==Status::Ok&&w.calls==3&&get<Word>(w,0x920)==0);}
 {Work w;CHECK(eqoa::ntgui_button_draw::run(w.state,w.scratch,w.api,{0,w.image,sizeof w.image})==Status::InvalidOwnership);CHECK(w.calls==0&&w.state.status==Status::Ok);CHECK(eqoa::ntgui_button_draw::run(w.state,w.scratch,w.api,{0x7ffff000,w.image,0x2000})==Status::InvalidOwnership);CHECK(eqoa::ntgui_button_draw::run(w.state,w.scratch,w.api,{0x60000,w.image,0xa2f})==Status::InvalidOwnership);}
 // All six alias pairs, as raw descriptors only: rejected before access/effects.
 for(unsigned pair=0;pair<6;++pair){alignas(16)std::uint8_t bytes[4096]{};State s;Scratch t;Services a;Object o{0x60000,bytes,sizeof bytes};State*sp=&s;Scratch*tp=&t;Services*ap=&a;
  switch(pair){case 0:sp=reinterpret_cast<State*>(&t);break;case 1:sp=reinterpret_cast<State*>(&a);break;case 2:sp=reinterpret_cast<State*>(bytes);break;case 3:tp=reinterpret_cast<Scratch*>(&a);break;case 4:tp=reinterpret_cast<Scratch*>(bytes);break;case 5:ap=reinterpret_cast<Services*>(bytes);break;}
  CHECK(eqoa::ntgui_button_draw::run(*sp,*tp,*ap,o)==Status::InvalidOwnership);bool unchanged=true;for(auto b:bytes)unchanged=unchanged&&b==0;CHECK(unchanged);
 }
 std::printf("{\"status\":\"passed\",\"assertions\":%u}\n",checks);return 0;
}
