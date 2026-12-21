#include "../label_property_native/property.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
namespace p=eqoa::ntgui_label_property;namespace l=eqoa::ntgui_label;namespace c=eqoa::ntgui_callbacks;
using W=std::uint32_t;using Image=std::array<unsigned char,2528>;
constexpr W BODY=0x30000,ELL=0x31000,OLD_BODY=0x32000,OLD_ELL=0x33000,FRESH1=0x34000,FRESH2=0x35000;
unsigned cases=0,checks=0;
void check(bool b){++checks;if(!b){std::fprintf(stderr,"failed case%u check%u\n",cases,checks);std::abort();}}
void put(Image&b,unsigned off,W v){std::memcpy(b.data()+off,&v,4);}W get(const Image&b,unsigned off){W v;std::memcpy(&v,b.data()+off,4);return v;}
enum Stage:unsigned {None,Inherited,Resolve,Release,Allocate,Measure};
struct Host {
 Image current{},desired{},previous{};
 std::array<std::array<unsigned char,96>,6> strings{};
 l::State state{};l::Services resources{};p::Services services{};
 std::uint64_t result=0x1122334455667788ULL,inherited_result=0x8123456789abcdefULL;
 unsigned events[64][3]{},calls=0,allocations=0,releases=0,selected=0,seen=0;Stage stage=None;
 bool reenter=false,service_fail=false,ordinary_zero=false;unsigned source_bad=0,fresh_bad=0;
 c::Node node{};c::Frame frame{};c::State callback_state{};c::Storage pool{&node,1,&frame,1,&callback_state};c::Services callback_services{};
 struct Snapshot {Image cur,des,prev;std::array<std::array<unsigned char,96>,6> strings;unsigned calls;} snapshot{};bool captured=false;
 Host(){
  for(auto&s:strings)s.fill(0xa5);
  std::memcpy(strings[0].data(),"new body",9);std::memcpy(strings[1].data(),"...",4);std::memcpy(strings[2].data(),"old body",9);std::memcpy(strings[3].data(),"old ell",8);
  put(current,0x924,OLD_BODY);put(current,0x928,OLD_ELL);put(current,0x930,0x55555555);put(current,0x98,7);put(current,0x9b8,0x3f800000);
  resources.user=this;resources.resolve=resolve;resources.allocate=allocate;resources.release=release;resources.measure=measure;services={this,inherited,&resources};
 }
 l::Object cur(){return{0x2550000,current.data(),current.size()};}l::Object des(){return{0x25a0000,desired.data(),desired.size()};}l::Object prev(){return{0x25b0000,previous.data(),previous.size()};}
 l::Status run(){return p::update(state,services,cur(),des(),prev(),result);}
 void change(bool body=true,bool ell=true,bool spacing=true,bool colors=true){if(body)put(desired,0x984,BODY);if(ell)put(desired,0x988,ELL);if(spacing)put(desired,0x9ac,17);if(colors)put(desired,0x9c0,0x12345678);}
 void mark(Stage s,unsigned a=0,unsigned b=0){check(calls<64);events[calls][0]=s;events[calls][1]=a;events[calls][2]=b;++calls;}
 bool ending(Stage s){
  if(s==stage&&++seen==selected){if(reenter){auto ret=run();check(ret==l::Status::Reentrant);}snapshot={current,desired,previous,strings,calls};captured=true;return !service_fail;}
  return true;
 }
 static Host& h(void*u){return*static_cast<Host*>(u);}
 static bool inherited(void*u,l::Object,l::Object,l::Object,std::uint64_t&r){auto&x=h(u);x.mark(Inherited);r=x.inherited_result;return x.ending(Inherited);}
 static bool resolve(void*u,W id,l::String&out){auto&x=h(u);x.mark(Resolve,id);
  if(id<BODY||(id-BODY)%0x1000||(id-BODY)/0x1000>=6)return false;
  unsigned i=(id-BODY)/0x1000;out={id,x.strings[i].data(),x.strings[i].size()};
  if(x.source_bad==1)out.id=id+1;else if(x.source_bad==2)out.bytes=65537;else if(x.source_bad==3)out.bytes=0;else if(x.source_bad==4){out.data=reinterpret_cast<unsigned char*>(UINTPTR_MAX-8);out.bytes=32;}else if(x.source_bad==5){out.data=reinterpret_cast<unsigned char*>(&out);out.bytes=sizeof out;}else if(x.source_bad==6){out.data=reinterpret_cast<unsigned char*>(&x.result);out.bytes=sizeof x.result;}else if(x.source_bad==7){out.data=reinterpret_cast<unsigned char*>(&x.resources);out.bytes=sizeof x.resources;}
  return x.ending(Resolve);
 }
 static bool release(void*u,W id){auto&x=h(u);x.mark(Release,id);++x.releases;return x.ending(Release);}
 static bool allocate(void*u,W n,l::String&out){auto&x=h(u);x.mark(Allocate,n);++x.allocations;unsigned i=x.allocations==1?4:5;out={BODY+W(i)*0x1000,x.strings[i].data(),x.strings[i].size()};
  if(x.ordinary_zero)out={};
  switch(x.fresh_bad){
   case 1:out.id=BODY;break;case 2:out.id=OLD_ELL;break;case 3:out.id=x.cur().id;break;case 4:out.id=x.des().id;break;case 5:out.id=x.prev().id;break;
   case 6:out.data=x.strings[0].data();break;case 7:out.data=x.current.data();break;case 8:out.data=x.desired.data();break;case 9:out.data=x.previous.data();break;
   case 10:out.data=reinterpret_cast<unsigned char*>(&x.state);break;case 11:out.data=reinterpret_cast<unsigned char*>(&x.result);break;case 12:out.data=reinterpret_cast<unsigned char*>(&x.services);break;case 13:out.data=reinterpret_cast<unsigned char*>(&x.resources);break;
   case 14:out.data=reinterpret_cast<unsigned char*>(&out);out.bytes=sizeof out;break;case 15:out.bytes=n-1;break;case 16:out.bytes=65537;break;case 17:out.data=reinterpret_cast<unsigned char*>(UINTPTR_MAX-8);out.bytes=32;break;
   case 18:out.id=0;break;case 19:out={0,nullptr,1};break;
   case 20:if(x.allocations==2)out={FRESH1,x.strings[4].data(),96};break;
   case 21:if(x.allocations==2)out={FRESH2,x.strings[4].data(),96};break;
  }
  return x.ending(Allocate);
 }
 static bool measure(void*u,W id,W scale,W spacing,W(&bounds)[4]){auto&x=h(u);x.mark(Measure,id,spacing);check(scale==0x3f800000);bounds[0]=0;bounds[1]=0x41800000;bounds[2]=0;bounds[3]=0x42400000;return x.ending(Measure);}
 void prefix(){check(captured);check(current==snapshot.cur&&desired==snapshot.des&&previous==snapshot.prev&&strings==snapshot.strings&&calls==snapshot.calls);check(result==0x1122334455667788ULL&&!state.busy);}
};
int main(){
 for(Stage stage:{Inherited,Resolve,Release,Allocate,Measure})for(unsigned selected=1;selected<=(stage==Inherited?1u:2u);++selected)for(bool reentry:{false,true}){
  ++cases;Host h;h.change();h.stage=stage;h.selected=selected;h.reenter=reentry;h.service_fail=!reentry;
  check(h.run()==(reentry?l::Status::Reentrant:l::Status::ServiceFailure));h.prefix();unsigned calls=h.calls;check(h.run()==h.state.status&&h.calls==calls);
 }
 for(unsigned missing=0;missing<6;++missing){++cases;Host h;h.change(false,missing==5,false,false);if(missing!=5)h.change(true,false,false,false);
  if(missing==0)h.services.inherited=nullptr;else if(missing==1)h.services.resources=nullptr;else if(missing==2)h.resources.release=nullptr;else if(missing==3)h.resources.resolve=nullptr;else if(missing==4)h.resources.allocate=nullptr;else h.resources.measure=nullptr;
  check(h.run()==l::Status::MissingService);check(!h.state.busy&&h.result==0x1122334455667788ULL);
  if(missing<2)check(h.calls==0);
  if(missing==5){check(get(h.current,0x928)==FRESH1);check(get(h.current,0x930)==0x55555555&&get(h.current,0x98)==7);}
 }
 for(std::uint64_t value:{0ULL,1ULL,0xffffffffULL,0x8000000000000000ULL,0xffffffffffffffffULL,0x123456789abcdef0ULL}){++cases;Host h;h.inherited_result=value;h.resources={};auto before=h.current;check(h.run()==l::Status::Ok&&h.result==value&&h.current==before&&h.calls==1);}
 {++cases;Host h;put(h.previous,0x984,BODY);put(h.previous,0x988,ELL);h.resources={};auto before=h.current;check(h.run()==l::Status::Ok&&h.current==before&&h.calls==1&&h.result==h.inherited_result);}
 {++cases;Host h;put(h.desired,0x984,BODY);put(h.previous,0x984,BODY);put(h.desired,0x988,ELL);put(h.previous,0x988,ELL);h.resources={};check(h.run()==l::Status::Ok&&h.calls==1);}
 {++cases;Host h;h.change(true,false,false,false);h.ordinary_zero=true;check(h.run()==l::Status::Ok);check(get(h.current,0x924)==0&&get(h.current,0x98)==2&&h.result==1);}
 {++cases;Host h;h.change(true,false,false,false);put(h.current,0x924,0);h.resources.release=nullptr;check(h.run()==l::Status::Ok&&h.releases==0&&h.result==1);}
 for(unsigned bad=1;bad<=7;++bad){++cases;Host h;h.change(true,false,false,false);h.source_bad=bad;check(h.run()==l::Status::InvalidOwnedInput);check(h.allocations==0&&get(h.current,0x924)==OLD_BODY&&get(h.current,0x98)==7&&h.result==0x1122334455667788ULL);}
 {++cases;Host h;h.change(true,false,false,false);h.strings[0].fill('A');check(h.run()==l::Status::UnterminatedString&&h.allocations==0&&get(h.current,0x924)==OLD_BODY);}
 for(unsigned bad=1;bad<=21;++bad){++cases;Host h;h.change(true,bad>=20,false,false);h.fresh_bad=bad;auto before=h.strings;check(h.run()==l::Status::InvalidAllocation);check(h.result==0x1122334455667788ULL&&!h.state.busy);if(bad<20){check(h.strings==before&&get(h.current,0x924)==OLD_BODY&&get(h.current,0x98)==7);}else{check(get(h.current,0x924)==FRESH1&&get(h.current,0x928)==OLD_ELL&&get(h.current,0x98)==2);check(h.strings[4][0]=='n'&&h.strings[5]==before[5]);}}
 // Aliasing the three original images is legal and retains full64 result.
 for(unsigned form=0;form<4;++form){++cases;Host h;auto current=h.cur(),desired=h.des(),previous=h.prev();if(form==0)desired=current;else if(form==1)previous=current;else if(form==2)previous=desired;else desired=previous=current;
  check(p::update(h.state,h.services,current,desired,previous,h.result)==l::Status::Ok&&h.result==h.inherited_result&&h.calls==1);}
 // Invalid image/control extents are rejected before services; the explicit
 // status word is still latched, following this owner's public convention.
 for(unsigned bad=0;bad<9;++bad){++cases;Host h;auto current=h.cur();if(bad==0)current.id=0;else if(bad==1)current.bytes=2527;else if(bad==2)current.bytes=65537;else if(bad==3)current.data=nullptr;else if(bad==4){current.data=reinterpret_cast<unsigned char*>(UINTPTR_MAX-8);}else if(bad==5)current.data=reinterpret_cast<unsigned char*>(&h.result);else if(bad==6)current.data=reinterpret_cast<unsigned char*>(&h.services);else if(bad==7)current.data=reinterpret_cast<unsigned char*>(&h.resources);else current.data=reinterpret_cast<unsigned char*>(&h.state);
  check(p::update(h.state,h.services,current,h.des(),h.prev(),h.result)==l::Status::InvalidOwnedInput&&h.calls==0&&h.result==0x1122334455667788ULL);}
 for(unsigned bad=0;bad<5;++bad){++cases;Host h;h.resources.callbacks=&h.pool;h.resources.callback_services=&h.callback_services;if(bad==0)h.pool.count=65537;else if(bad==1)h.pool.capacity=65537;else if(bad==2)h.pool.nodes=reinterpret_cast<c::Node*>(UINTPTR_MAX-8);else if(bad==3)h.pool.frames=reinterpret_cast<c::Frame*>(UINTPTR_MAX-1);else h.pool.state=reinterpret_cast<c::State*>(UINTPTR_MAX-1);
  check(h.run()==l::Status::InvalidOwnedInput&&h.calls==0&&h.result==0x1122334455667788ULL);}
 std::printf("{\"status\":\"passed\",\"cases\":%u,\"checks\":%u}\n",cases,checks);
}
