#include "property.hpp"
#include <cstring>
#include <initializer_list>
namespace eqoa::ntgui_label_property {
namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){if(!an||!bn)return false;auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool span(const void*p,std::size_t n){return p&&n&&reinterpret_cast<std::uintptr_t>(p)<=UINTPTR_MAX-n;}
Word get(Object o,std::size_t at){Word v;std::memcpy(&v,o.data+at,4);return v;}
void put(Object o,std::size_t at,Word v){std::memcpy(o.data+at,&v,4);}
Status fail(State&s,Status v){if(s.status==Status::Ok)s.status=v;return s.status;}
bool callback_spans(const ntgui_label::Services&r){
 if(r.callback_services&&!span(r.callback_services,sizeof(*r.callback_services)))return false;
 if(!r.callbacks)return true;
 if(!span(r.callbacks,sizeof(*r.callbacks)))return false;
 const auto&c=*r.callbacks;
 return c.count<=65536&&c.capacity<=65536&&(!c.count||span(c.nodes,std::size_t(c.count)*sizeof(*c.nodes)))&&(!c.capacity||span(c.frames,std::size_t(c.capacity)*sizeof(*c.frames)))&&(!c.state||span(c.state,sizeof(*c.state)));
}
bool callback_overlap(const ntgui_label::Services&r,const void*p,std::size_t n){
 if(r.callback_services&&overlap(p,n,r.callback_services,sizeof(*r.callback_services)))return true;
 if(!r.callbacks)return false;
 if(overlap(p,n,r.callbacks,sizeof(*r.callbacks)))return true;
 const auto&c=*r.callbacks;
 return (c.state&&overlap(p,n,c.state,sizeof(*c.state)))||(c.count&&overlap(p,n,c.nodes,std::size_t(c.count)*sizeof(*c.nodes)))||(c.capacity&&overlap(p,n,c.frames,std::size_t(c.capacity)*sizeof(*c.frames)));
}
class Engine {
 State& state;const Services& services;Object current,desired,previous;std::uint64_t&output;
 String allocated[2]{};Word allocation_count=0;
 bool accept(bool ok){if(state.status!=Status::Ok)return false;if(!ok)fail(state,Status::ServiceFailure);return ok;}
 bool controls(const void*p,std::size_t n)const{return overlap(p,n,this,sizeof(*this))||overlap(p,n,&state,sizeof(state))||overlap(p,n,&services,sizeof(services))||overlap(p,n,services.resources,sizeof(*services.resources))||overlap(p,n,&output,sizeof(output))||callback_overlap(*services.resources,p,n);}
 bool duplicate(Id id,Id other_owned,Id& result){
  const auto&r=*services.resources;
  if(!r.resolve||!r.allocate){fail(state,Status::MissingService);return false;}
  String source{};if(!accept(r.resolve(r.user,id,source)))return false;
  if(source.id!=id||source.bytes>65536||!span(source.data,source.bytes)||controls(source.data,source.bytes)||overlap(source.data,source.bytes,&source,sizeof(source))){fail(state,Status::InvalidOwnedInput);return false;}
  std::size_t n=0;while(n<source.bytes&&source.data[n])++n;
  if(n==source.bytes){fail(state,Status::UnterminatedString);return false;}++n;
  String fresh{};if(!accept(r.allocate(r.user,Word(n),fresh)))return false;
  if(!fresh.id){if(fresh.data||fresh.bytes){fail(state,Status::InvalidAllocation);return false;}result=0;return true;}
  if(fresh.bytes<n||fresh.bytes>65536||!span(fresh.data,fresh.bytes)||fresh.id==source.id||fresh.id==other_owned||fresh.id==current.id||fresh.id==desired.id||fresh.id==previous.id||controls(fresh.data,fresh.bytes)||overlap(fresh.data,fresh.bytes,source.data,source.bytes)||overlap(fresh.data,fresh.bytes,&source,sizeof(source))||overlap(fresh.data,fresh.bytes,&fresh,sizeof(fresh))||overlap(fresh.data,fresh.bytes,&result,sizeof(result))){fail(state,Status::InvalidAllocation);return false;}
  for(auto image:{current,desired,previous})if(overlap(fresh.data,fresh.bytes,image.data,image.bytes)){fail(state,Status::InvalidAllocation);return false;}
  for(Word i=0;i<allocation_count;++i)if(fresh.id==allocated[i].id||overlap(fresh.data,fresh.bytes,allocated[i].data,allocated[i].bytes)){fail(state,Status::InvalidAllocation);return false;}
  allocated[allocation_count++]=fresh;std::memcpy(fresh.data,source.data,n);result=fresh.id;return true;
 }
 bool replace(std::size_t input,std::size_t owned,bool&changed){
  Id wanted=get(desired,input);
  if(wanted==get(previous,input)||!wanted)return true;
  const auto&r=*services.resources;Id old=get(current,owned);
  if(old){if(!r.release){fail(state,Status::MissingService);return false;}if(!accept(r.release(r.user,old)))return false;}
  // The original reloads the requested pointer after the release callback.
  wanted=get(desired,input);Id copy=0;
  if(!duplicate(wanted,get(current,owned==0x924?0x928:0x924),copy))return false;
  put(current,owned,copy);changed=true;return true;
 }
 static bool measure_bridge(void*user,Id text,Word scale,Word spacing,Word(&bounds)[4]){auto&e=*static_cast<Engine*>(user);const auto&r=*e.services.resources;return e.accept(r.measure(r.user,text,scale,spacing,bounds));}
 bool refresh(){
  ntgui_label::State local;auto resources=*services.resources;
  if(resources.measure){resources.user=this;resources.measure=measure_bridge;}
  auto result=ntgui_label::run(local,resources,0x1544e0,current);
  if(state.status!=Status::Ok)return false;
  if(result!=Status::Ok){fail(state,result);return false;}
  return true;
 }
public:
 Engine(State&s,const Services&f,Object c,Object d,Object p,std::uint64_t&o):state(s),services(f),current(c),desired(d),previous(p),output(o){}
 void run(){
  std::uint64_t result=0;if(!accept(services.inherited(services.user,current,desired,previous,result)))return;
  bool changed=false;if(!replace(0x984,0x924,changed))return;if(changed){result=1;put(current,0x98,2);}
  changed=false;if(!replace(0x988,0x928,changed))return;if(changed){result=1;if(!refresh())return;put(current,0x98,2);}
  Word spacing=get(desired,0x9ac);if(spacing!=get(previous,0x9ac)){put(current,0x9ac,spacing);result=1;if(!refresh())return;put(current,0x98,2);}
  bool same=true;for(Word i=0;i<4;++i)if(get(desired,0x9c0+4*i)!=get(previous,0x9c0+4*i))same=false;
  if(!same){std::uint64_t value;std::memcpy(&value,desired.data+0x9c0,8);put(current,0x98,2);result=1;std::memcpy(current.data+0x9c0,&value,8);std::memcpy(&value,desired.data+0x9c8,8);std::memcpy(current.data+0x9c8,&value,8);}
  output=result;
 }
};
}
Status update(State&state,const Services&services,Object current,Object desired,Object previous,std::uint64_t&result) noexcept {
 if(state.status!=Status::Ok)return state.status;
 if(state.busy)return fail(state,Status::Reentrant);
 if(!services.inherited||!services.resources)return fail(state,Status::MissingService);
 if(!span(services.resources,sizeof(*services.resources)))return fail(state,Status::InvalidOwnedInput);
 if(overlap(&state,sizeof(state),&services,sizeof(services))||overlap(&state,sizeof(state),services.resources,sizeof(*services.resources))||overlap(&state,sizeof(state),&result,sizeof(result))||overlap(&result,sizeof(result),&services,sizeof(services))||overlap(&result,sizeof(result),services.resources,sizeof(*services.resources)))return fail(state,Status::InvalidOwnedInput);
 for(auto image:{current,desired,previous})if(!image.id||image.bytes<2528||image.bytes>65536||!span(image.data,image.bytes)||overlap(image.data,image.bytes,&state,sizeof(state))||overlap(image.data,image.bytes,&services,sizeof(services))||overlap(image.data,image.bytes,services.resources,sizeof(*services.resources))||overlap(image.data,image.bytes,&result,sizeof(result)))return fail(state,Status::InvalidOwnedInput);
 if(services.resources->callbacks&&(overlap(services.resources->callbacks,sizeof(*services.resources->callbacks),&state,sizeof(state))||overlap(services.resources->callbacks,sizeof(*services.resources->callbacks),&services,sizeof(services))||overlap(services.resources->callbacks,sizeof(*services.resources->callbacks),&result,sizeof(result))||overlap(services.resources->callbacks,sizeof(*services.resources->callbacks),services.resources,sizeof(*services.resources))))return fail(state,Status::InvalidOwnedInput);
 for(auto image:{current,desired,previous})if(services.resources->callbacks&&overlap(image.data,image.bytes,services.resources->callbacks,sizeof(*services.resources->callbacks)))return fail(state,Status::InvalidOwnedInput);
 if(!callback_spans(*services.resources))return fail(state,Status::InvalidOwnedInput);
 for(auto image:{current,desired,previous})if(callback_overlap(*services.resources,image.data,image.bytes))return fail(state,Status::InvalidOwnedInput);
 if(callback_overlap(*services.resources,&state,sizeof(state))||callback_overlap(*services.resources,&services,sizeof(services))||callback_overlap(*services.resources,&result,sizeof(result))||callback_overlap(*services.resources,services.resources,sizeof(*services.resources)))return fail(state,Status::InvalidOwnedInput);
 state.busy=true;struct Guard{State&s;~Guard(){s.busy=false;}}guard{state};Engine engine(state,services,current,desired,previous,result);engine.run();return state.status;
}
}
