#include "properties.hpp"
#include <cstdio>
#include <cstring>
#include <cstdlib>
using namespace eqoa::ntgui_composite_property;
static unsigned checks=0;static void check(bool b){++checks;if(!b){std::printf("failed assertion %u\n",checks);std::exit(1);}}
struct Owner {
 unsigned char a[0x1000]{},b[0x1000]{},c[0x1000]{};State state;Result result{0xabcdef0123456789ull};Services services{this,0x14e7f8,resolve,invoke};unsigned calls=0,mode=0;
 Object live(){return{0x2100000,a,sizeof a};}Object desired(){return{0x2101000,b,sizeof b};}Object previous(){return{0x2102000,c,sizeof c};}
 void set(unsigned char*p,unsigned off,Word v){std::memcpy(p+off,&v,4);}Word get(unsigned char*p,unsigned off){Word v;std::memcpy(&v,p+off,4);return v;}
 Status run(){return notify(state,services,live(),desired(),previous(),result);}
 static bool resolve(void*u,Object,Word slot,Id&out){auto&o=*static_cast<Owner*>(u);out=o.mode==1&&slot==0x130?0:0x3000000+slot;return true;}
 static bool invoke(void*u,Id method,Object,const Arguments&){auto&o=*static_cast<Owner*>(u);++o.calls;
  if(o.mode==2&&o.calls==1){check(o.run()==Status::Reentrant);return true;}
  if(o.mode==3&&method==0x3000130)return false;return true;
 }
};
int main(){
 {Owner o;o.set(o.b,0x86c,99);check(o.run()==Status::Ok);check(o.get(o.a,0x86c)==99&&o.result.value==1&&o.calls==0);}
 {Owner o;check(o.run()==Status::Ok);check(o.result.value==0&&o.calls==0);}
 for(unsigned mode=0;mode<4;++mode){Owner o;o.mode=mode;o.set(o.b,0x5a0,16);o.set(o.b,0x86c,99);const auto status=o.run();
  check(status==(mode==0?Status::Ok:mode==1?Status::MissingMethod:mode==2?Status::Reentrant:Status::ServiceFailure));
  if(mode==0){check(o.calls==6);check(o.result.value==1&&o.get(o.a,0x86c)==99);}
  else{check(o.result.value==0xabcdef0123456789ull&&o.get(o.a,0x86c)==0);check(!o.state.busy);const auto calls=o.calls;check(o.run()==status&&o.calls==calls);}
 }
 {Owner o;o.services.core_method=0;check(o.run()==Status::UnsupportedBase);check(o.state.failed_at==0&&o.calls==0);}
 {Owner o;o.set(o.b,0x5a0,16);o.services.method=nullptr;check(o.run()==Status::MissingService);check(o.state.failed_at==0x84&&o.calls==0);}
 {Owner o;o.set(o.b,0x5a0,16);o.services.invoke=nullptr;check(o.run()==Status::MissingService);check(o.state.failed_at==0x3000084&&o.calls==0);}
 {Owner o;auto shortImage=o.live();shortImage.bytes=0x86f;check(notify(o.state,o.services,shortImage,o.desired(),o.previous(),o.result)==Status::InvalidOwnedInput);check(o.state.status==Status::Ok&&o.result.value==0xabcdef0123456789ull);}
 {Owner o;auto image=o.live();image.data=reinterpret_cast<unsigned char*>(&o.state);check(notify(o.state,o.services,image,o.desired(),o.previous(),o.result)==Status::InvalidOwnedInput);check(o.state.status==Status::Ok);}
 {Owner o;auto image=o.live();image.data=reinterpret_cast<unsigned char*>(UINTPTR_MAX-8);check(notify(o.state,o.services,image,o.desired(),o.previous(),o.result)==Status::InvalidOwnedInput);check(o.state.status==Status::Ok);}
 std::printf("%u composite property boundary assertions passed\n",checks);return 0;
}
