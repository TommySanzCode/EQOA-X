#include "properties.hpp"
#include <cstring>
namespace eqoa::ntgui_property_lifecycle {namespace {
bool span(const void*p,std::size_t n){return p&&n&&std::uintptr_t(p)<=UINTPTR_MAX-n;}
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){if(!an||!bn)return false;auto x=std::uintptr_t(a),y=std::uintptr_t(b);return x<=y?y-x<an:x-y<bn;}
Word read(Object o,unsigned at){Word v;std::memcpy(&v,o.data+at,4);return v;}
std::uint64_t wide(Object o,unsigned at){std::uint64_t v;std::memcpy(&v,o.data+at,8);return v;}
void put(Object o,unsigned at,Word v){std::memcpy(o.data+at,&v,4);}
void putwide(Object o,unsigned at,std::uint64_t v){std::memcpy(o.data+at,&v,8);}
std::uint64_t extend(Word v){return std::uint64_t(v)|((v&0x80000000u)?0xffffffff00000000ULL:0);}
Status fail(State&s,Status e){if(s.status==Status::Ok)s.status=e;return s.status;}
struct Engine {
 State&s;const Services&svc;Object live,desired,previous;
 bool call(Word slot,Word count=0,Word a=0,Word b=0){
  if(!svc.method){fail(s,Status::MissingService);return false;}Id method=0;
  bool ok=svc.method(svc.user,live,slot,method);if(s.status!=Status::Ok)return false;if(!ok){fail(s,Status::ServiceFailure);return false;}
  if(!method){if(slot==0xdc)return true;fail(s,Status::MissingMethod);return false;}
  if(!svc.invoke){fail(s,Status::MissingService);return false;}Arguments args{count,{extend(a),extend(b)}};
  ok=svc.invoke(svc.user,method,live,args);if(!ok)fail(s,Status::ServiceFailure);return s.status==Status::Ok;
 }
 bool core(std::uint64_t& result){
  bool changed=false,geometry=false,position_size=false;
  if(wide(desired,0x5a0)!=wide(previous,0x5a0)){changed=geometry=position_size=true;if(!call(0x84,2,read(desired,0x5a0),read(desired,0x5a4)))return false;}
  if(read(desired,0x5ac)!=read(previous,0x5ac)||read(desired,0x5b0)!=read(previous,0x5b0)){changed=geometry=position_size=true;if(!call(0x8c,2,read(desired,0x5ac),read(desired,0x5b0)))return false;}
  if(read(desired,0x5d4)!=read(previous,0x5d4)){changed=geometry=true;if(!call(0xa4,1,read(desired,0x5d4)))return false;}
  const bool color=read(desired,0x5d0)!=read(previous,0x5d0);if(color){put(live,0x5d0,read(desired,0x5d0));changed=true;}
  const bool vector=std::memcmp(desired.data+0x5c0,previous.data+0x5c0,16)!=0;
  if(vector){putwide(live,0x5c0,wide(desired,0x5c0));putwide(live,0x5c8,wide(desired,0x5c8));changed=true;}
  if(read(desired,0x5d8)!=read(previous,0x5d8))changed=true;
  const Word flag=read(desired,0x5dc);const bool flag_changed=flag!=read(previous,0x5dc);if(flag_changed){put(live,0x5dc,flag);changed=true;}
  const Word value=read(desired,0x5f8);if(value!=read(previous,0x5f8)){put(live,0x5f8,value);changed=true;}
  if(color||vector||flag_changed||position_size)put(live,0x98,2);
  if(geometry&&!call(0xdc))return false;result=changed?1:0;return true;
 }
 bool primitive(std::uint64_t&result){
  if(!core(result))return false;
  if(read(desired,0x8d0)!=read(previous,0x8d0)){const Word color=read(desired,0x8d0);put(live,0x98,2);result=1;put(live,0x8c0,color);put(live,0x8b0,color);put(live,0x8d0,color);live.data[0x8c3]=0;}
  const Word border=read(desired,0x8d4);if(border!=read(previous,0x8d4)){put(live,0x8d4,border);put(live,0x98,2);result=1;}return true;
 }
};
}
Status run(State&s,const Services&svc,Word entry,Object live,Object desired,Object previous,Result&result) noexcept {
 const Object images[]={live,desired,previous};const std::size_t need=entry==0x15662c?2320:1568;
 const void*controls[]={&s,&svc,&result};const std::size_t sizes[]={sizeof s,sizeof svc,sizeof result};
 for(unsigned i=0;i<3;++i)if(!span(controls[i],sizes[i]))return Status::InvalidOwnedInput;
 for(unsigned i=0;i<3;++i)for(unsigned j=i+1;j<3;++j)if(overlap(controls[i],sizes[i],controls[j],sizes[j]))return Status::InvalidOwnedInput;
 for(const auto&o:images){if(!o.id||o.bytes<need||o.bytes>65536||!span(o.data,o.bytes))return Status::InvalidOwnedInput;for(unsigned i=0;i<3;++i)if(overlap(o.data,o.bytes,controls[i],sizes[i]))return Status::InvalidOwnedInput;}
 if(s.status!=Status::Ok)return s.status;if(s.busy)return fail(s,Status::Reentrant);
 if(entry!=0x14e7f8&&entry!=0x15662c)return fail(s,Status::UnknownEntry);
 s.busy=true;Engine engine{s,svc,live,desired,previous};std::uint64_t value=0;bool okay=entry==0x14e7f8?engine.core(value):engine.primitive(value);
 if(okay&&s.status==Status::Ok)result.value=value;s.busy=false;return s.status;
}
}
