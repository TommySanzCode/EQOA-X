#include "properties.hpp"
#include <cstring>
namespace eqoa::ntgui_composite_property {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){auto x=std::uintptr_t(a),y=std::uintptr_t(b);return an&&bn&&(x<=y?y-x<an:x-y<bn);}
Word read(Object o,unsigned off){Word v;std::memcpy(&v,o.data+off,4);return v;}
std::uint64_t wide(Object o,unsigned off){std::uint64_t v;std::memcpy(&v,o.data+off,8);return v;}
void put(Object o,unsigned off,Word value){std::memcpy(o.data+off,&value,4);}
struct Engine {
 State&s;const Services&v;Object live,desired,previous;
 bool fail(Status status,Word at){if(s.status==Status::Ok){s.status=status;s.failed_at=at;}return false;}
 bool method(Object o,Word slot,Id&out){
  if(!v.method)return fail(Status::MissingService,slot);const bool okay=v.method(v.user,o,slot,out);
  if(s.status!=Status::Ok)return false;return okay||fail(Status::ServiceFailure,slot);
 }
 bool invoke(Id method,Object o,const Arguments&args){
  if(!v.invoke)return fail(Status::MissingService,method);const bool okay=v.invoke(v.user,method,o,args);
  if(s.status!=Status::Ok)return false;return okay||fail(Status::ServiceFailure,method);
 }
 static bool resolve_cb(void*u,Object o,Word slot,Id&out){return static_cast<Engine*>(u)->method(o,slot,out);}
 static bool invoke_cb(void*u,Id method,Object o,const Arguments&args){return static_cast<Engine*>(u)->invoke(method,o,args);}
 bool virtual_zero(Word slot){Id address=0;if(!method(live,slot,address))return false;if(!address)return fail(Status::MissingMethod,slot);return invoke(address,live,{});}
 bool run(std::uint64_t&value){
  if(v.core_method!=0x14e7f8)return fail(Status::UnsupportedBase,v.core_method);
  ntgui_property_lifecycle::State core;ntgui_property_lifecycle::Result result;const ntgui_property_lifecycle::Services services{this,resolve_cb,invoke_cb};
  const auto status=ntgui_property_lifecycle::run(core,services,v.core_method,live,desired,previous,result);s.core_status=Word(status);
  if(s.status!=Status::Ok)return false;if(status!=ntgui_property_lifecycle::Status::Ok)return fail(Status::CoreFailure,v.core_method);value=result.value;
  if(wide(desired,0x5a0)!=wide(previous,0x5a0)||read(desired,0x5ac)!=read(previous,0x5ac)||read(desired,0x5b0)!=read(previous,0x5b0)){
   if(!virtual_zero(0x130)||!virtual_zero(0x12c)||!invoke(0x150ad0,live,{})||!invoke(0x15018c,live,{}))return false;value=1;
  }
  const Word flag=read(desired,0x86c);if(flag!=read(previous,0x86c)){put(live,0x86c,flag);value=1;}return true;
 }
};
}
Status notify(State&s,const Services&services,Object live,Object desired,Object previous,Result&result) noexcept {
 const void*controls[]={&s,&services,&result};const std::size_t sizes[]={sizeof s,sizeof services,sizeof result};
 for(unsigned a=0;a<3;++a)for(unsigned b=0;b<a;++b)if(overlap(controls[a],sizes[a],controls[b],sizes[b]))return Status::InvalidOwnedInput;
 const Object images[]={live,desired,previous};for(const auto&o:images){
  if(!o.id||!o.data||o.bytes<0x870||o.bytes>65536||std::uintptr_t(o.data)>UINTPTR_MAX-o.bytes)return Status::InvalidOwnedInput;
  for(unsigned i=0;i<3;++i)if(overlap(o.data,o.bytes,controls[i],sizes[i]))return Status::InvalidOwnedInput;
 }
 if(s.status!=Status::Ok)return s.status;if(s.busy){s.status=Status::Reentrant;s.failed_at=0x14fe0c;return s.status;}
 s.busy=true;Engine engine{s,services,live,desired,previous};std::uint64_t value=0;
 if(engine.run(value)&&s.status==Status::Ok)result.value=value;s.busy=false;return s.status;
}
}
