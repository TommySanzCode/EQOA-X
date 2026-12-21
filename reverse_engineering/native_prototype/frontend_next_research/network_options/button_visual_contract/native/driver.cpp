#include "button.hpp"
#include <iostream>
#include <vector>
namespace B=eqoa::ntgui_button_visual;
std::vector<std::int64_t> trace;
bool apply(void*,B::Target target,const B::Property* p,std::uint32_t count){trace.insert(trace.end(),{3,std::int64_t(target),count});for(unsigned i=0;i<count;++i){trace.push_back(p[i].id);if(p[i].color)for(auto b:p[i].color->bytes)trace.push_back(b);else trace.push_back(p[i].scalar);}return true;}
bool draw(void*,B::Target target){trace.insert(trace.end(),{5,std::int64_t(target)});return true;}
bool invalidated(void*){trace.push_back(6);return true;}
int main(){
 B::State state;B::Config config;B::Scratch scratch;const B::Services services{nullptr,apply,draw};char op;
 while(std::cin>>op){trace.clear();std::int64_t result=0;B::Status status=B::Status::Ok;
  if(op=='C'){B::Color* c[]={&config.nonzero.primary,&config.nonzero.secondary,&config.nonzero.text,&config.zero.primary,&config.zero.secondary,&config.zero.text};unsigned n;for(auto p:c)for(auto& b:p->bytes){std::cin>>n;b=std::uint8_t(n);}std::cin>>config.nonzero.style>>config.zero.style;continue;}
  if(op=='S'){auto& t=state.transition;std::cin>>state.selected>>state.active>>t.current>>t.goal>>t.divisor>>t.fraction;continue;}
  if(op=='I')status=B::initialize(state);
  else if(op=='E'){unsigned type;std::int64_t unused;std::cin>>type>>unused;status=B::event(state,std::uint16_t(type),result);}
  else if(op=='R')status=B::reset(state);
  else if(op=='D')status=B::draw(state,config,scratch,services);
  else if(op=='U'){B::StateDelta delta;std::cin>>delta.before>>delta.after>>delta.inherited_result;trace.push_back(2);status=B::state_property_after_base(state,delta,nullptr,invalidated,result);}
  else return 3;
  if(status!=B::Status::Ok)return 2;
  auto& t=state.transition;std::cout<<state.selected<<' '<<state.active<<' '<<t.current<<' '<<t.goal<<' '<<t.divisor<<' '<<t.fraction<<' '<<result<<' '<<trace.size();for(auto v:trace)std::cout<<' '<<v;std::cout<<'\n';
 }
}
