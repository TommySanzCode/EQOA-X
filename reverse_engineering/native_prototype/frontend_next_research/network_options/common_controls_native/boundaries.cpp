#include "controls.hpp"
#include <cstdio>
using namespace eqoa::ntgui_common_controls;
static unsigned checks;
#define CHECK(x) do{++checks;if(!(x)){std::printf("FAIL line %u\n",__LINE__);return 1;}}while(0)
struct Owner {Word calls=0,fail_at=0,reenter_at=0,globals[4]={1,2,1,4};State*state=nullptr;Services*api=nullptr;
 static bool call(Owner&o){++o.calls;if(o.calls==o.reenter_at)set(*o.state,*o.api,o.globals,1,0,0);return o.calls!=o.fail_at;}
 static bool property(void*p,Word,Value){return call(*static_cast<Owner*>(p));}static bool opacity(void*p,Word,Value){return call(*static_cast<Owner*>(p));}
};
int main(){
 for(Word fail_at=1;fail_at<=4;++fail_at){State state;Owner owner;owner.fail_at=fail_at;Services api{&owner,Owner::property,Owner::opacity};owner.state=&state;owner.api=&api;
  CHECK(set(state,api,owner.globals,1,0,0)==Status::ServiceFailure);CHECK(state.failed_entry==(fail_at==1?0x14c93c:0x14d070));CHECK(state.completed_calls==fail_at-1&&!state.busy&&owner.calls==fail_at);
  CHECK(hide(state,api,owner.globals)==Status::ServiceFailure&&owner.calls==fail_at);
 }
 {State state;Owner owner;Services api{&owner,Owner::property,nullptr};CHECK(hide(state,api,owner.globals)==Status::InvalidInput&&state.failed_entry==0x137358&&!state.busy&&!owner.calls);}
 {State state;Owner owner;Services api{&owner,Owner::property,Owner::opacity};owner.reenter_at=1;owner.state=&state;owner.api=&api;CHECK(set(state,api,owner.globals,1,0,0)==Status::Reentrant&&state.failed_entry==0x10a218&&owner.calls==1&&!state.busy&&state.completed_calls==0);}
 {State state;Owner owner;Services api{&owner,Owner::property,Owner::opacity};owner.globals[0]=owner.globals[2]=0;CHECK(hide(state,api,owner.globals)==Status::Ok&&!owner.calls&&!state.busy);}
 {State state;Owner owner;Services api{&owner,Owner::property,Owner::opacity};CHECK(set(state,api,owner.globals,1,0,0)==Status::Ok&&state.completed_calls==4);CHECK(set(state,api,owner.globals,1,1,0)==Status::Ok&&state.completed_calls==8&&!state.busy);}
 {State state;Owner owner;Services api{&owner,Owner::property,Owner::opacity};auto&aliased=*reinterpret_cast<Word(*)[4]>(&state);CHECK(set(state,api,aliased,1,0,0)==Status::InvalidInput&&!owner.calls);}
 std::printf("%u native common-control boundary assertions passed\n",checks);return 0;
}
