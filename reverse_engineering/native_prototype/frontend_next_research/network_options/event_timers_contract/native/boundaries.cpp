#include "timers.hpp"
#include <cstdio>
#include <cstring>
namespace T=eqoa::ntgui_timers;
using U=std::uint64_t;unsigned cases=0,checks=0;
#define CHECK(x) do{++checks;if(!(x)){std::printf("failure line%d\n",__LINE__);return 1;}}while(false)
struct Test {T::Node nodes[3]{};T::Frame frames[4]{};T::State state{};T::Storage s{nodes,3,frames,4,&state};T::Services services{};unsigned calls=0,fail=0,reenter=0,mode=0;T::Word now=1;T::Id allocation=0x2200000;bool bad=false;Test();};
bool entered(Test& t){++t.calls;if(t.calls==t.reenter){auto status=T::cancel(t.s,t.services,0);if(status!=T::Status::Reentrant)t.bad=true;}return t.calls!=t.fail;}
bool clock(void* p,T::Word& w){auto& t=*static_cast<Test*>(p);w=t.now;return entered(t);}
bool allocate(void* p,T::Word bytes,T::Id& id){auto& t=*static_cast<Test*>(p);if(bytes!=32)t.bad=true;id=t.allocation;return entered(t);}
bool release(void* p,T::Id){return entered(*static_cast<Test*>(p));}
bool error(void* p,T::Id value){auto& t=*static_cast<Test*>(p);if(value!=0x4fcda8)t.bad=true;return entered(t);}
bool call(void* p,T::Id,U widget,U userdata,T::Id payload){auto& t=*static_cast<Test*>(p);if(widget!=0xffffffff81234567ull||userdata!=0xfedcba9876543210ull||payload)t.bad=true;
 if(!entered(t))return false;
 if(t.mode==1)return T::cancel(t.s,t.services,t.nodes[1].id)==T::Status::Ok;
 if(t.mode==2)return T::advance(t.s,t.services)==T::Status::Ok;
 if(t.mode==3){T::Id id=0;return T::schedule(t.s,t.services,1,77,88,99,id)==T::Status::Ok;}
 return true;
}
Test::Test(){for(unsigned i=0;i<3;++i)nodes[i].id=0x2200000+32*i;state.budget=100;services={this,::clock,allocate,release,error,call};}
void seed(Test& t,unsigned count=1){t.state.head=t.nodes[0].id;for(unsigned i=0;i<count;++i){auto& n=t.nodes[i];n.live=true;n.words[0]=1;n.words[1]=0;n.words[2]=0xaabbccdd;n.words[3]=0x81234567;n.words[4]=0x76543210;n.words[5]=0xfedcba98;n.words[6]=0x31000010;n.words[7]=i+1<count?t.nodes[i+1].id:0;}}
int main(){
 for(unsigned failure=1;failure<=5;++failure){++cases;Test t;seed(t);t.fail=failure;
  CHECK(T::advance(t.s,t.services)==T::Status::ServiceFailure);CHECK(t.calls==failure&&!t.bad&&t.state.depth==0&&t.state.previous==0);
  if(failure<=2){CHECK(t.state.head==t.nodes[0].id&&t.nodes[0].live&&t.nodes[0].words[0]==1);}else{CHECK(t.state.head==0&&t.nodes[0].words[0]==0);CHECK(t.nodes[0].live==(failure==3));}
  const auto before=t.calls;CHECK(T::advance(t.s,t.services)==T::Status::ServiceFailure&&t.calls==before);
 }
 {++cases;Test t;seed(t);t.fail=6;CHECK(T::advance(t.s,t.services)==T::Status::ServiceFailure);CHECK(t.calls==6&&!t.nodes[0].live&&t.state.previous==0&&t.state.depth==0);}
 for(unsigned where=1;where<=3;++where){++cases;Test t;seed(t);t.reenter=where;CHECK(T::advance(t.s,t.services)==T::Status::Reentrant);CHECK(t.calls==where&&!t.bad&&t.state.depth==0);CHECK(t.nodes[0].live==(where!=3));}
 {++cases;Test t;t.fail=2;T::Id out=123;CHECK(T::schedule(t.s,t.services,5,7,9,11,out)==T::Status::ServiceFailure);CHECK(out==123&&t.nodes[0].live&&t.state.head==0&&t.nodes[0].words[0]==0&&t.state.depth==0);}
 {++cases;Test t;t.allocation=0;t.fail=3;T::Id out=123;CHECK(T::schedule(t.s,t.services,5,7,9,11,out)==T::Status::ServiceFailure);CHECK(out==123&&!t.nodes[0].live&&t.state.head==0&&t.calls==3);}
 {++cases;Test t;t.allocation=0;T::Id out=123;CHECK(T::schedule(t.s,t.services,5,7,9,11,out)==T::Status::Ok);CHECK(out==0&&t.calls==3&&!t.nodes[0].live);}
 {++cases;Test t;seed(t);t.allocation=t.nodes[0].id;T::Id out=123;CHECK(T::schedule(t.s,t.services,5,7,9,11,out)==T::Status::InvalidId);CHECK(out==123&&t.nodes[0].words[0]==1&&t.nodes[0].live);}
 {++cases;Test t;t.allocation=0x33000000;T::Id out=123;CHECK(T::schedule(t.s,t.services,5,7,9,11,out)==T::Status::InvalidId);CHECK(out==123&&t.state.head==0);}
 {++cases;Test t;seed(t,2);t.mode=1;CHECK(T::advance(t.s,t.services)==T::Status::ReleasedReference);CHECK(t.state.head==0&&!t.nodes[0].live&&!t.nodes[1].live&&t.state.previous==0&&t.state.depth==0);}
 {++cases;Test t;seed(t);t.mode=3;t.s.capacity=1;CHECK(T::advance(t.s,t.services)==T::Status::DepthExceeded);CHECK(!t.nodes[0].live&&t.state.head==0&&t.state.depth==0);}
 {++cases;Test t;seed(t,2);t.nodes[1].words[7]=t.nodes[0].id;t.nodes[0].words[0]=100;t.nodes[1].words[0]=100;t.state.budget=4;T::Id out=123;CHECK(T::schedule(t.s,t.services,5,7,9,11,out)==T::Status::BudgetExceeded);CHECK(out==123&&t.calls==1&&t.nodes[0].words[0]==100&&t.state.depth==0);}
 {++cases;Test t;t.services.clock=nullptr;CHECK(T::advance(t.s,t.services)==T::Status::InvalidService);CHECK(t.calls==0&&t.state.depth==0);}
 {++cases;Test t;seed(t);t.services.release=nullptr;CHECK(T::cancel(t.s,t.services,t.nodes[0].id)==T::Status::InvalidService);CHECK(t.state.head==0&&t.nodes[0].live&&t.state.depth==0);}
 {++cases;Test t;seed(t);t.services.call=nullptr;CHECK(T::advance(t.s,t.services)==T::Status::InvalidService);CHECK(!t.nodes[0].live&&t.state.head==0&&t.calls==3&&t.state.previous==0);}
 for(unsigned which=0;which<5;++which){++cases;Test t;T::Id* out=nullptr;if(which==0)out=&t.state.head;if(which==1)out=&t.nodes[0].words[1];if(which==2)out=reinterpret_cast<T::Id*>(&t.frames[0]);if(which==3)out=reinterpret_cast<T::Id*>(&t.services);if(which==4)out=reinterpret_cast<T::Id*>(&t.s);
  CHECK(T::schedule(t.s,t.services,1,2,3,4,*out)==T::Status::AliasedOutput);CHECK(t.calls==0&&t.state.depth==0&&t.state.head==0);
 }
 for(unsigned which=0;which<6;++which){++cases;Test t;if(which==0)t.s.count=65537;if(which==1)t.s.nodes=nullptr;if(which==2)t.s.frames=nullptr;if(which==3)t.s.capacity=0;if(which==4)t.s.state=nullptr;if(which==5)t.s.state=reinterpret_cast<T::State*>(t.nodes);
  CHECK(T::advance(t.s,t.services)==T::Status::InvalidStorage);CHECK(t.calls==0&&t.state.status==T::Status::Ok);
 }
 {++cases;Test t;const auto* service=reinterpret_cast<const T::Services*>(&t.nodes[0]);unsigned char before[sizeof(t.nodes)];std::memcpy(before,t.nodes,sizeof(t.nodes));CHECK(T::advance(t.s,*service)==T::Status::InvalidStorage);CHECK(std::memcmp(before,t.nodes,sizeof(t.nodes))==0&&t.state.status==T::Status::Ok&&t.calls==0);}
 {++cases;Test t;seed(t);t.nodes[0].live=false;CHECK(T::cancel(t.s,t.services,t.nodes[0].id)==T::Status::ReleasedReference);CHECK(t.calls==0&&t.state.head==t.nodes[0].id&&t.state.depth==0);}
 std::printf("{\"status\":\"passed\",\"cases\":%u,\"checks\":%u}\n",cases,checks);return 0;
}
