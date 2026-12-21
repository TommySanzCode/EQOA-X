#include "button.hpp"
#include <cstdio>
#include <cstring>
namespace B=eqoa::ntgui_button_visual;
unsigned checks=0,cases=0;
#define CHECK(x) do{++checks;if(!(x)){std::printf("failure line%d\n",__LINE__);return 1;}}while(false)
struct Calls {B::State* state=nullptr;unsigned calls=0,fail_at=0,reenter_at=0;bool bad_order=false;};
bool count(Calls& c){++c.calls;if(c.calls==c.reenter_at){std::int64_t result=999;const auto status=B::event(*c.state,8,result);if(status!=B::Status::Reentrant||result!=999)c.bad_order=true;}return c.calls!=c.fail_at;}
bool apply(void* user,B::Target target,const B::Property* p,std::uint32_t n){auto& c=*static_cast<Calls*>(user);if(target==B::Target::Pane){if(n!=3||p[0].id!=0x12||p[1].id!=0x39||p[2].id!=0x48)c.bad_order=true;}else if(n!=1||p[0].id!=0xc8)c.bad_order=true;return count(c);}
bool draw(void* user,B::Target){return count(*static_cast<Calls*>(user));}
bool dirty(void* user){return count(*static_cast<Calls*>(user));}
struct Mutation {B::State* state;unsigned panels=0,labels=0;unsigned colors[2]{};};
bool mutate(void* user,B::Target target,const B::Property* p,std::uint32_t){
 auto& m=*static_cast<Mutation*>(user);
 if(target==B::Target::Pane){if(m.panels++==0){m.state->selected=0;m.state->transition.current=500;m.state->transition.fraction=32768;}}
 else if(m.labels<2)m.colors[m.labels++]=p[0].color->bytes[0];
 return true;
}
bool child(void*,B::Target){return true;}
int main(){
 B::Config config;for(auto& b:config.nonzero.primary.bytes)b=255;B::Scratch scratch;
 for(unsigned failed=1;failed<=4;++failed){++cases;B::State state;Calls calls{&state,0,failed,0,false};B::Services service{&calls,apply,draw};std::int64_t result=999;
  CHECK(B::event(state,5,result)==B::Status::Ok);CHECK(result==0x14b6c8);
  CHECK(B::draw(state,config,scratch,service)==B::Status::ServiceFailure);CHECK(calls.calls==failed&&!calls.bad_order);CHECK(!state.busy&&state.transition.current==125&&state.transition.fraction==8192);
  CHECK(B::draw(state,config,scratch,service)==B::Status::ServiceFailure);CHECK(calls.calls==failed);CHECK(B::reset(state)==B::Status::ServiceFailure);CHECK(state.selected==1);
 }
 for(unsigned reentry=1;reentry<=4;++reentry){++cases;B::State state;state.active=1;Calls calls{&state,0,0,reentry,false};B::Services service{&calls,apply,draw};
  CHECK(B::draw(state,config,scratch,service)==B::Status::Reentrant);CHECK(calls.calls==reentry&&!calls.bad_order);CHECK(!state.busy&&state.transition.current==125);
 }
 for(unsigned field=0;field<8;++field){++cases;B::State state;state.active=1;Calls calls{&state};B::Services service{&calls,apply,draw};
  if(field==0)state.transition.goal=0;
  if(field==1)state.transition.goal=1000001;
  if(field==2)state.transition.divisor=0;
  if(field==3)state.transition.divisor=1025;
  if(field==4)state.transition.current=-1;
  if(field==5)state.transition.current=1001;
  if(field==6)state.transition.fraction=-1;
  if(field==7)state.transition.fraction=65537;
  CHECK(B::draw(state,config,scratch,service)==B::Status::UnsupportedDescriptor);CHECK(calls.calls==0&&!state.busy);
 }
 {++cases;B::State state;Calls calls{&state};B::Services service{&calls,nullptr,draw};
  CHECK(B::draw(state,config,scratch,service)==B::Status::Ok);CHECK(calls.calls==2);
  state.active=1;state.transition.current=1000;CHECK(B::draw(state,config,scratch,service)==B::Status::Ok);CHECK(state.active==0&&calls.calls==4);
  CHECK(B::reset(state)==B::Status::Ok);CHECK(B::draw(state,config,scratch,service)==B::Status::InvalidService);CHECK(calls.calls==4&&state.transition.current==0);
 }
 {++cases;B::State state;Calls calls{&state};B::Services service{&calls,apply,nullptr};CHECK(B::draw(state,config,scratch,service)==B::Status::InvalidService);CHECK(!state.busy&&calls.calls==0);}
 {++cases;B::State state;CHECK(B::event(state,5,state.transition.goal)==B::Status::InvalidOwnedInput);CHECK(state.transition.goal==1000&&state.active==0&&state.status==B::Status::Ok);
  B::StateDelta delta{0,1,9};CHECK(B::state_property_after_base(state,delta,nullptr,nullptr,delta.inherited_result)==B::Status::InvalidOwnedInput);CHECK(delta.inherited_result==9&&state.active==0);
 }
 {++cases;B::State state;Calls calls{&state,0,1,0,false};B::StateDelta delta{0,1,9};std::int64_t result=99;
  CHECK(B::state_property_after_base(state,delta,&calls,dirty,result)==B::Status::ServiceFailure);CHECK(result==99&&calls.calls==1&&state.selected==1&&state.active==1&&state.transition.current==0&&!state.busy);
 }
 {++cases;B::State state;B::StateDelta delta{7,7,-123};std::int64_t result=99;
  CHECK(B::state_property_after_base(state,delta,nullptr,nullptr,result)==B::Status::Ok);CHECK(result==-123&&state.active==0);
 }
 {++cases;B::State state;state.selected=-7;state.active=9;state.transition={3,0,0,-1};CHECK(B::initialize(state)==B::Status::Ok);CHECK(state.selected==-7&&state.active==0&&state.transition.current==0&&state.transition.goal==1000&&state.transition.divisor==8&&state.transition.fraction==0);}
 for(unsigned a=0;a<4;++a)for(unsigned b=a+1;b<4;++b){
  ++cases;B::State state;B::Config owned_config{};B::Scratch owned_scratch{};B::Services service{};
  unsigned char before_state[sizeof(state)],before_config[sizeof(owned_config)],before_scratch[sizeof(owned_scratch)],before_service[sizeof(service)];
  std::memcpy(before_state,&state,sizeof(state));std::memcpy(before_config,&owned_config,sizeof(owned_config));std::memcpy(before_scratch,&owned_scratch,sizeof(owned_scratch));std::memcpy(before_service,&service,sizeof(service));
  void* p[]={&state,&owned_config,&owned_scratch,&service};p[b]=p[a];
  // No mis-typed storage is dereferenced: every pair must be rejected before
  // even reading State.status or calling a borrowed service.
  CHECK(B::draw(*static_cast<B::State*>(p[0]),*static_cast<const B::Config*>(p[1]),*static_cast<B::Scratch*>(p[2]),*static_cast<const B::Services*>(p[3]))==B::Status::InvalidOwnedInput);
  CHECK(std::memcmp(before_state,&state,sizeof(state))==0&&std::memcmp(before_config,&owned_config,sizeof(owned_config))==0&&std::memcmp(before_scratch,&owned_scratch,sizeof(owned_scratch))==0&&std::memcmp(before_service,&service,sizeof(service))==0);
 }
 {++cases;B::State state;state.active=1;state.selected=1;B::Config owned_config{};for(auto& v:owned_config.nonzero.text.bytes)v=255;
  Mutation mutation{&state};B::Services service{&mutation,mutate,child};
  CHECK(B::draw(state,owned_config,scratch,service)==B::Status::Ok);CHECK(mutation.labels==1&&mutation.colors[0]==31&&state.selected==0&&state.transition.current==500&&state.transition.fraction==32768);
  CHECK(B::draw(state,owned_config,scratch,service)==B::Status::Ok);CHECK(mutation.labels==2&&mutation.colors[1]==111&&state.transition.current==563&&state.transition.fraction==36896);
 }
 std::printf("{\"status\":\"passed\",\"cases\":%u,\"checks\":%u}\n",cases,checks);
}
