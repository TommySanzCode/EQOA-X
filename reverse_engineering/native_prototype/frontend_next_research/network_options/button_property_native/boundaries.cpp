#include "properties.hpp"
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_button_property;
static unsigned checks;
#define CHECK(x) do{++checks;if(!(x)){std::printf("FAIL %u\n",__LINE__);return 1;}}while(0)
struct Owner {State*state=nullptr;Services*api=nullptr;Object live{},desired{},previous{};unsigned calls=0,fail=0,reenter=0;
 static bool parent(void*p,Object,Object,Object,std::uint64_t&result){auto&o=*static_cast<Owner*>(p);++o.calls;result=0x1122334455667788ull;if(o.reenter){Result nested{99};notify(*o.state,*o.api,o.live,o.desired,o.previous,nested);if(nested.value!=99)return false;}return o.calls!=o.fail;}
 static bool invoke(void*p,Word,Word){auto&o=*static_cast<Owner*>(p);return ++o.calls!=o.fail;}
 static bool properties(void*p,Word,const Property*,std::size_t){auto&o=*static_cast<Owner*>(p);return ++o.calls!=o.fail;}
};
int main(){
 static State state;static std::uint8_t live[0xa30],desired[0xa30],previous[0xa30];Owner owner{&state,nullptr,{1,live,sizeof live},{0x10000,desired,sizeof desired},{0x20000,previous,sizeof previous}};Services api{&owner,0x15662c,Owner::parent,Owner::invoke,Owner::properties};owner.api=&api;
 auto reset=[&](){state={};std::memset(live,0,sizeof live);std::memset(desired,0,sizeof desired);std::memset(previous,0,sizeof previous);owner.calls=owner.fail=owner.reenter=0;};
 reset();Result result{99};CHECK(notify(state,api,owner.live,owner.desired,owner.previous,result)==Status::Ok&&result.value==0x1122334455667788ull&&owner.calls==1&&!state.busy);
 reset();owner.fail=1;result.value=99;CHECK(notify(state,api,owner.live,owner.desired,owner.previous,result)==Status::ServiceFailure&&state.failed_at==0x15662c&&result.value==99&&!state.busy);CHECK(notify(state,api,owner.live,owner.desired,owner.previous,result)==Status::ServiceFailure&&owner.calls==1);
 reset();owner.reenter=1;CHECK(notify(state,api,owner.live,owner.desired,owner.previous,result)==Status::Reentrant&&result.value==99&&!state.busy&&owner.calls==1);
 reset();auto missing=api;missing.parent=nullptr;CHECK(notify(state,missing,owner.live,owner.desired,owner.previous,result)==Status::MissingService&&owner.calls==0);
 reset();auto base=api;base.parent_method=0x14b6c8;CHECK(notify(state,base,owner.live,owner.desired,owner.previous,result)==Status::UnsupportedParent&&owner.calls==0);
 reset();CHECK(notify(state,api,{1,live,sizeof live-1},owner.desired,owner.previous,result)==Status::InvalidOwnedInput&&state.status==Status::Ok&&!owner.calls);
 reset();CHECK(notify(state,api,owner.live,owner.desired,owner.previous,result,{nullptr,1,1})==Status::InvalidOwnedInput&&state.status==Status::Ok&&!owner.calls);
 reset();Property seed[2]{};CHECK(notify(state,api,owner.live,owner.desired,owner.previous,result,{seed,2,4})==Status::InvalidOwnedInput&&state.status==Status::Ok&&!owner.calls);
 reset();desired[0x990]=1;desired[0x9c0]=1;CHECK(notify(state,api,owner.live,owner.desired,owner.previous,result)==Status::MissingCallerStack&&state.missing_slot==0&&state.failed_at==0x1628a0&&result.value==99&&!state.busy);CHECK(owner.calls==3&&state.pane_count==1&&state.label_count==1&&state.label_known==2);
 std::printf("%u Button native boundary assertions passed\n",checks);return 0;
}
