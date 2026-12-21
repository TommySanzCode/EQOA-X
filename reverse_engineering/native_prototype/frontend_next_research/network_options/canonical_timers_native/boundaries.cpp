#include "timers.hpp"
#include <cstdio>
#include <cstring>
namespace T=eqoa::ntgui_canonical_timers;
using T::Word;using T::Id;using T::Value;
namespace {
unsigned checks=0;
#define CHECK(x) do {++checks;if(!(x)){std::printf("failed line %u: %s\n",__LINE__,#x);return 1;}}while(0)
struct Fixture {
 alignas(8) std::uint8_t image[4096]{};alignas(8) Word nodes[2][8]{};bool live[2]{};Word clock=1,fail=0,calls=0,releases=0,errors=0,callbacks=0;bool empty=false,reenter=false,cancel_next=false;
 T::Region regions[3];T::World world;T::Services api;T::State state;T::Arguments args;T::Result result{0xabcdef01};
 Fixture():regions{{0x2100000,image,sizeof image},{0x2200000,reinterpret_cast<std::uint8_t*>(nodes),sizeof nodes},{0x502efc,reinterpret_cast<std::uint8_t*>(&clock),4}},world{regions,3},api{this,observe_live,allocate,release,error,call,nullptr}{state.budget=100;args.function=0x31000010;args.widget=0x81234567;args.userdata=0x87654321abcdef01ull;}
 template<class V>V get(unsigned off){V v;std::memcpy(&v,image+off,sizeof v);return v;}
 template<class V>void put(unsigned off,V v){std::memcpy(image+off,&v,sizeof v);}
 T::Status run(Word entry=0x151b00){return T::run(state,world,api,entry,0x2100000,args,result);}
 void seed(unsigned i,Word remaining,Id next=0){live[i]=true;nodes[i][0]=remaining;nodes[i][1]=0;nodes[i][3]=0x81234567;nodes[i][4]=0xabcdef01;nodes[i][5]=0x87654321;nodes[i][6]=0x31000010;nodes[i][7]=next;put<Word>(0xfbc,0x2200000);}
 static bool observe_live(void*u,Id id,bool&out){auto&f=*static_cast<Fixture*>(u);if(f.fail==5)return false;if(id<0x2200000||id>=0x2200040||(id&31))return false;out=f.live[(id-0x2200000)/32];return true;}
 static bool allocate(void*u,Word bytes,Id&out){auto&f=*static_cast<Fixture*>(u);++f.calls;if(bytes!=32)return false;out=0;if(!f.empty)for(unsigned i=0;i<2;++i)if(!f.live[i]){f.live[i]=true;out=0x2200000+i*32;break;}if(f.reenter){f.reenter=false;f.run(0x151b6c);}return f.fail!=1;}
 static bool release(void*u,Id id){auto&f=*static_cast<Fixture*>(u);++f.releases;if(f.fail==2)return false;f.live[(id-0x2200000)/32]=false;if(f.reenter){f.reenter=false;f.run(0x151b6c);}return true;}
 static bool error(void*u,Id message){auto&f=*static_cast<Fixture*>(u);++f.errors;return message==0x4fcda8&&f.fail!=3;}
 static bool call(void*u,Id fn,Value widget,Value userdata,Id payload){auto&f=*static_cast<Fixture*>(u);++f.callbacks;if(fn!=0x31000010||widget!=0xffffffff81234567ull||userdata!=0x87654321abcdef01ull||payload)return false;if(f.cancel_next){f.cancel_next=false;T::Arguments args;args.timer=0x2200020;T::Result out;const auto status=T::run(f.state,f.world,f.api,0x151b6c,0x2100000,args,out);if(status!=T::Status::Ok)return false;}return f.fail!=4;}
};
}
int main(){
 {Fixture f;CHECK(f.run()==T::Status::Ok);CHECK(f.result.timer==0x2200000&&f.live[0]&&f.get<Word>(0xfbc)==0x2200000);CHECK(f.nodes[0][0]==2&&f.nodes[0][1]==0&&f.nodes[0][2]==0&&f.nodes[0][3]==0x81234567);CHECK(f.nodes[0][4]==0xabcdef01&&f.nodes[0][5]==0x87654321&&f.nodes[0][6]==0x31000010&&f.nodes[0][7]==0);}
 {Fixture f;f.empty=true;CHECK(f.run()==T::Status::Ok);CHECK(f.calls==1&&f.errors==1&&f.result.timer==0&&f.get<Word>(0xfbc)==0);}
 {Fixture f;f.seed(0,1);CHECK(f.run(0x151bd8)==T::Status::Ok);CHECK(!f.live[0]&&f.releases==1&&f.callbacks==1&&f.get<Word>(0xfbc)==0);CHECK(f.get<Value>(0xfc0)==1&&f.result.timer==0xabcdef01);}
 {Fixture f;f.put<Value>(0xfc0,1);f.api={};CHECK(f.run(0x151bd8)==T::Status::Ok);CHECK(f.result.timer==0xabcdef01&&f.state.budget==99);}
 {Fixture f;f.args.timer=0;f.api={};CHECK(f.run(0x151b6c)==T::Status::Ok);CHECK(f.state.budget==100&&f.result.timer==0xabcdef01);}
 {Fixture f;f.state.budget=0;CHECK(f.run()==T::Status::BudgetExceeded);CHECK(f.state.failed_at==0x151b00&&f.calls==0&&f.result.timer==0xabcdef01);}
 {Fixture f;f.fail=1;CHECK(f.run()==T::Status::ServiceFailure);CHECK(f.state.failed_at==0x11b6f0&&f.live[0]&&f.get<Word>(0xfbc)==0&&f.nodes[0][6]==0);CHECK(f.result.timer==0xabcdef01);}
 {Fixture f;f.seed(0,1);f.fail=2;CHECK(f.run(0x151bd8)==T::Status::ServiceFailure);CHECK(f.live[0]&&f.get<Word>(0xfbc)==0&&f.nodes[0][0]==0);CHECK(f.callbacks==0&&f.get<Value>(0xfc0)==0);}
 {Fixture f;f.empty=true;f.fail=3;CHECK(f.run()==T::Status::ServiceFailure);CHECK(f.errors==1&&f.get<Word>(0xfbc)==0&&f.result.timer==0xabcdef01);}
 {Fixture f;f.seed(0,1);f.fail=4;CHECK(f.run(0x151bd8)==T::Status::ServiceFailure);CHECK(f.state.failed_at==0x31000010&&!f.live[0]&&f.callbacks==1&&f.get<Value>(0xfc0)==0);const auto budget=f.state.budget;f.fail=0;CHECK(f.run()==T::Status::ServiceFailure&&f.state.budget==budget&&f.calls==0);}
 {Fixture f;f.seed(0,1);f.api.call=nullptr;CHECK(f.run(0x151bd8)==T::Status::MissingService);CHECK(f.state.failed_at==0x31000010&&!f.live[0]&&f.get<Word>(0xfbc)==0);}
 {Fixture f;f.api.allocate=nullptr;CHECK(f.run()==T::Status::MissingService);CHECK(f.state.failed_at==0x11b6f0&&f.calls==0);}
 {Fixture f;f.seed(0,1);f.api.live=nullptr;CHECK(f.run(0x151bd8)==T::Status::MissingService);CHECK(f.state.failed_at==0x2200000&&f.nodes[0][0]==1);}
 {Fixture f;f.seed(0,1);f.live[0]=false;CHECK(f.run(0x151bd8)==T::Status::ReleasedReference);CHECK(f.state.failed_at==0x2200000&&f.nodes[0][0]==1);}
 {Fixture f;f.seed(0,1,0x2200020);f.seed(1,100);f.cancel_next=true;CHECK(f.run(0x151bd8)==T::Status::ReleasedReference);CHECK(f.state.failed_at==0x2200020&&f.callbacks==1&&f.releases==2&&!f.live[0]&&!f.live[1]);}
 {Fixture f;f.seed(0,1);f.reenter=true;CHECK(f.run(0x151bd8)==T::Status::Reentrant);CHECK(!f.live[0]&&f.get<Word>(0xfbc)==0&&f.callbacks==0&&f.state.depth==0);}
 {Fixture f;f.reenter=true;CHECK(f.run()==T::Status::Reentrant);CHECK(f.live[0]&&f.get<Word>(0xfbc)==0&&f.state.depth==0);}
 {Fixture f;f.state.depth=8;f.state.callback_scope[7]=true;CHECK(f.run()==T::Status::DepthExceeded);CHECK(f.calls==0&&f.state.depth==8);}
 {Fixture f;f.seed(0,100,0x2200000);f.args.timer=0x2200020;f.state.budget=4;CHECK(f.run(0x151b6c)==T::Status::BudgetExceeded);CHECK(f.state.budget==0&&f.releases==0);}
 {Fixture f;f.regions[2].address=0x502ef8;CHECK(f.run()==T::Status::UnmappedField);CHECK(f.state.failed_at==0x502efc&&f.calls==0);}
 {Fixture f;f.regions[1].data=f.image;CHECK(f.run()==T::Status::InvalidOwnership);CHECK(f.state.status==T::Status::Ok&&f.state.budget==100);}
 {Fixture f;f.regions[1].address=0x2100020;CHECK(f.run()==T::Status::InvalidOwnership);}
 {Fixture f;f.world.count=129;CHECK(f.run()==T::Status::InvalidOwnership);}
 {Fixture f;CHECK(f.run(0x111111)==T::Status::UnknownEntry);CHECK(f.state.failed_at==0x111111&&f.calls==0);}
 std::printf("%u canonical timer boundary assertions passed\n",checks);return 0;
}
