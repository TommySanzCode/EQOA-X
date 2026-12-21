#include "properties.hpp"
#include <cstring>
#include <initializer_list>
namespace eqoa::ntgui_button_property {namespace {
bool span(const void*p,std::size_t n){return !n||(p&&std::uintptr_t(p)<=UINTPTR_MAX-n);}
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){if(!an||!bn)return false;auto x=std::uintptr_t(a),y=std::uintptr_t(b);return x<=y?y-x<an:x-y<bn;}
Word read(Object o,unsigned at){Word v;std::memcpy(&v,o.data+at,4);return v;}
std::uint64_t wide(Object o,unsigned at){std::uint64_t v;std::memcpy(&v,o.data+at,8);return v;}
void put(Object o,unsigned at,Word v){std::memcpy(o.data+at,&v,4);}
void putwide(Object o,unsigned at,std::uint64_t v){std::memcpy(o.data+at,&v,8);}
std::uint64_t extend(Word v){return std::uint64_t(v)|((v&0x80000000u)?0xffffffff00000000ull:0);}
Status fail(State&s,Status value,Word entry){if(s.status==Status::Ok){s.status=value;s.failed_at=entry;}return s.status;}
struct Engine {
 State&s;const Services&api;Object live,desired,previous;std::uint64_t value=0;
 bool invoke(Word entry){if(!api.invoke){fail(s,Status::MissingService,entry);return false;}const bool okay=api.invoke(api.user,entry,live.id);if(!okay)fail(s,Status::ServiceFailure,entry);return s.status==Status::Ok;}
 bool property(bool label,Word index,Word key,std::uint64_t bits,unsigned color=0){
  if(index>=64){fail(s,Status::RequestOverflow,0x1623f0);return false;}auto&out=label?s.label[index]:s.pane[index];out={key,bits,color?live.data+color:nullptr,color?16u:0u};if(label)s.label_known|=std::uint64_t(1)<<index;return true;
 }
 bool color(unsigned at,Word key,bool selected,bool label){
  if(std::memcmp(desired.data+at,previous.data+at,16)==0)return true;
  const auto a=wide(desired,at),b=wide(desired,at+8);putwide(live,at,a);putwide(live,at+8,b);value=1;
  const Word mode=read(live,0x91c);const bool active=selected?std::int32_t(mode)>=1&&std::int32_t(mode)<3:mode==0;
  if(read(live,0x920)==0&&active){
   // Both original label color stores use PANE count as their index. Delivery
   // later uses LABEL count. Preserve the gap and its caller-stack dependency.
   if(!property(label,s.pane_count,key,extend(live.id+at),at))return false;if(label)++s.label_count;else++s.pane_count;
  }return true;
 }
 bool transaction(bool label){
  const Word count=label?s.label_count:s.pane_count;if(!count)return true;
  if(label)for(Word i=0;i<count;++i)if(!(s.label_known&(std::uint64_t(1)<<i))){s.missing_slot=i;fail(s,Status::MissingCallerStack,0x1628a0);return false;}
  if(!api.properties){fail(s,Status::MissingService,0x14c93c);return false;}
  const Word target=read(live,label?0x914:0x910);const bool okay=api.properties(api.user,target,label?s.label:s.pane,count);if(!okay)fail(s,Status::ServiceFailure,0x14c93c);return s.status==Status::Ok;
 }
 bool run(){
  if(api.parent_method!=0x15662c){fail(s,Status::UnsupportedParent,api.parent_method);return false;}if(!api.parent){fail(s,Status::MissingService,0x15662c);return false;}
  const bool okay=api.parent(api.user,live,desired,previous,value);if(!okay)fail(s,Status::ServiceFailure,0x15662c);if(s.status!=Status::Ok)return false;
  if(read(desired,0x91c)!=read(previous,0x91c)){put(live,0x91c,read(desired,0x91c));put(live,0x920,1);value=1;putwide(live,0x940,0);putwide(live,0x928,0);if(!invoke(0x14d160))return false;}
  const bool position=wide(desired,0x5a0)!=wide(previous,0x5a0);if(position)value=1;
  const bool size=read(desired,0x5ac)!=read(previous,0x5ac)||read(desired,0x5b0)!=read(previous,0x5b0);if(size)value=1;
  if(!color(0x990,0x12,false,false)||!color(0x950,0x12,true,false)||!color(0x9a0,0x39,false,false)||!color(0x960,0x39,true,false)||!color(0x9c0,0xc8,false,true)||!color(0x980,0xc8,true,true))return false;
  constexpr unsigned offsets[]={0x9d4,0x9d8,0x9dc,0x9e0};constexpr Word keys[]={0x3c,0x3e,0x40,0x42};
  for(unsigned i=0;i<4;++i)if(read(desired,offsets[i])!=read(previous,offsets[i])){put(live,offsets[i],read(desired,offsets[i]));if(!property(false,s.pane_count,keys[i],extend(read(live,offsets[i]))))return false;++s.pane_count;value=1;}
  const Word text=read(desired,0x9f8);if(extend(text)==extend(read(previous,0x9f8))){/* Original leaves the pending text field alone. */}
  else if(text){if(!property(true,s.label_count,0xc6,extend(text)))return false;++s.label_count;value=1;}
  for(unsigned i=0;i<2;++i){const unsigned at=0xa24+i*4;if(read(desired,at)!=read(previous,at)){put(live,at,read(desired,at));if(!property(true,s.label_count,i?0xd2:0xd0,extend(read(desired,at))))return false;++s.label_count;value=1;}}
  if(s.pane_count){if(!transaction(false)||!invoke(0x14d160))return false;}if(!transaction(true))return false;
  if(position&&!invoke(0x1629fc))return false;if(size&&!invoke(0x162a50))return false;return true;
 }
};
}
Status notify(State&s,const Services&api,Object live,Object desired,Object previous,Result&out,CallerStack caller) noexcept {
 const void*controls[]={&s,&api,&out,&caller};const std::size_t sizes[]={sizeof s,sizeof api,sizeof out,sizeof caller};
 for(unsigned i=0;i<4;++i){if(!span(controls[i],sizes[i]))return Status::InvalidOwnedInput;for(unsigned j=0;j<i;++j)if(overlap(controls[i],sizes[i],controls[j],sizes[j]))return Status::InvalidOwnedInput;}
 for(const auto&o:{live,desired,previous}){if(!o.id||o.bytes<0xa30||o.bytes>65536||o.id>0xffffffffu-o.bytes||!span(o.data,o.bytes))return Status::InvalidOwnedInput;for(unsigned i=0;i<4;++i)if(overlap(o.data,o.bytes,controls[i],sizes[i]))return Status::InvalidOwnedInput;}
 if(caller.count>64||!span(caller.label,caller.count*sizeof(Property))||(caller.count<64&&(caller.known>>caller.count)))return Status::InvalidOwnedInput;
 if(caller.count)for(unsigned i=0;i<4;++i)if(overlap(caller.label,caller.count*sizeof(Property),controls[i],sizes[i]))return Status::InvalidOwnedInput;
 if(s.status!=Status::Ok)return s.status;if(s.busy)return fail(s,Status::Reentrant,0x1623f0);s.busy=true;s.pane_count=s.label_count=s.missing_slot=0;s.label_known=caller.known;
 for(Word i=0;i<caller.count;++i)if(caller.known&(std::uint64_t(1)<<i))s.label[i]=caller.label[i];
 Engine e{s,api,live,desired,previous};if(e.run()&&s.status==Status::Ok)out.value=e.value;s.busy=false;return s.status;
}
}
