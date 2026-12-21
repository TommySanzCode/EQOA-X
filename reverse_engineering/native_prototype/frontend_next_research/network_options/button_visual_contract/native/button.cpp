#include "button.hpp"
#include <cstddef>
#include <cstring>
namespace eqoa::ntgui_button_visual {
namespace {
bool separate(const void* a,std::size_t an,const void* b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x>=an:x-y>=bn;}
Status fail(State& s,Status value){if(s.status==Status::Ok)s.status=value;return s.status;}
bool begin(State& s){if(s.status!=Status::Ok)return false;if(s.busy){fail(s,Status::Reentrant);return false;}s.busy=true;return true;}
struct Guard {State& s;~Guard(){s.busy=false;}};
void restart(State& s){s.active=1;s.transition.current=0;s.transition.fraction=0;}
bool valid(const Transition& t){return t.goal>=1&&t.goal<=1000000&&t.divisor>=1&&t.divisor<=1024&&t.current>=0&&t.current<=t.goal&&t.fraction>=0&&t.fraction<=65536;}
bool advance(Transition& t){
 if(t.current==t.goal)return true;
 t.current+=(t.goal-t.current+t.divisor-1)/t.divisor;
 if(t.current>t.goal)t.current=t.goal;
 t.fraction=(t.current*65536)/t.goal;return false;
}
std::int64_t floor16(std::int64_t value){return value>=0?value/65536:-((-value+65535)/65536);}
std::int32_t signed_word(std::uint32_t value){std::int32_t result;std::memcpy(&result,&value,4);return result;}
std::int32_t interpolate(std::int32_t from,std::int32_t to,std::int64_t fraction){
 const auto delta=signed_word(std::uint32_t(to)-std::uint32_t(from));
 return signed_word(std::uint32_t(from)+std::uint32_t(floor16(std::int64_t(delta)*fraction)));
}
void colors(Color& out,const Color& from,const Color& to,std::int64_t fraction){for(unsigned i=0;i<16;++i)out.bytes[i]=std::uint8_t(interpolate(from.bytes[i],to.bytes[i],fraction));}
bool accept(State& s,bool success){if(s.status!=Status::Ok)return false;if(!success){fail(s,Status::ServiceFailure);return false;}return true;}
}
Status initialize(State& s) noexcept {
 if(!begin(s))return s.status;
 Guard guard{s};s.active=0;s.transition={0,1000,8,0};return Status::Ok;
}
Status event(State& s,std::uint16_t type,std::int64_t& result) noexcept {
 if(!separate(&s,sizeof(s),&result,sizeof(result)))return Status::InvalidOwnedInput;
 if(!begin(s))return s.status;
 Guard guard{s};
 if(type>=5&&type<8){s.selected=1;restart(s);}
 else if(type>=8&&type<11){s.selected=0;restart(s);}
 // 162960 keeps v0 loaded with14b6c8 through the actual no-op base callback.
 result=0x14b6c8;return Status::Ok;
}
Status reset(State& s) noexcept {
 if(!begin(s))return s.status;
 Guard guard{s};s.selected=0;restart(s);return Status::Ok;
}
Status state_property_after_base(State& s,const StateDelta& delta,void* user,bool (*invalidate)(void*),std::int64_t& result) noexcept {
 if(!separate(&s,sizeof(s),&delta,sizeof(delta))||!separate(&s,sizeof(s),&result,sizeof(result))||!separate(&delta,sizeof(delta),&result,sizeof(result)))return Status::InvalidOwnedInput;
 if(!begin(s))return s.status;
 Guard guard{s};
 if(delta.before==delta.after){result=delta.inherited_result;return Status::Ok;}
 if(!invalidate)return fail(s,Status::InvalidService);
 s.selected=delta.after;restart(s);
 if(!accept(s,invalidate(user)))return s.status;
 result=1;return Status::Ok;
}
Status draw(State& s,const Config& config,Scratch& scratch,const Services& services) noexcept {
 const void* p[]={&s,&config,&scratch,&services};const std::size_t n[]={sizeof(s),sizeof(config),sizeof(scratch),sizeof(services)};
 for(unsigned i=0;i<4;++i)for(unsigned j=i+1;j<4;++j)if(!separate(p[i],n[i],p[j],n[j]))return Status::InvalidOwnedInput;
 if(!begin(s))return s.status;
 Guard guard{s};
 if(s.active&&!valid(s.transition))return fail(s,Status::UnsupportedDescriptor);
 if(!services.draw||(s.active&&s.transition.current!=s.transition.goal&&!services.apply))return fail(s,Status::InvalidService);
 if(s.active){
  const auto& from=s.selected?config.zero:config.nonzero;const auto& to=s.selected?config.nonzero:config.zero;
  if(advance(s.transition))s.active=0;
  else {
   colors(scratch.primary,from.primary,to.primary,s.transition.fraction);
   colors(scratch.secondary,from.secondary,to.secondary,s.transition.fraction);
   const auto style=interpolate(from.style,to.style,s.transition.fraction);
   colors(scratch.text,from.text,to.text,s.transition.fraction);
   scratch.pane[0]={0x12,&scratch.primary,0};scratch.pane[1]={0x39,&scratch.secondary,0};scratch.pane[2]={0x48,nullptr,style};
   scratch.label[0]={0xc8,&scratch.text,0};
   if(!accept(s,services.apply(services.user,Target::Pane,scratch.pane,3)))return s.status;
   if(!accept(s,services.apply(services.user,Target::Label,scratch.label,1)))return s.status;
  }
 }
 // Original14b6c8 primitive draw does nothing between these service groups.
 if(!accept(s,services.draw(services.user,Target::Pane)))return s.status;
 if(!accept(s,services.draw(services.user,Target::Label)))return s.status;
 return Status::Ok;
}
}
