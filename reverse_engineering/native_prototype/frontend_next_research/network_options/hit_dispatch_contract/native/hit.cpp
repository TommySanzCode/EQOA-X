#include "hit.hpp"
#include <cstring>
namespace eqoa::ntgui_hit {
namespace {
std::int32_t signed_word(Word w){std::int32_t v;std::memcpy(&v,&w,4);return v;}
std::int32_t add(std::int32_t a,std::int32_t b){return signed_word(Word(a)+Word(b));}
std::int32_t subtract(std::int32_t a,std::int32_t b){return signed_word(Word(a)-Word(b));}
struct Guard{State& s;~Guard(){s.busy=false;}};
bool accept(State& s,bool success){if(s.status!=Status::Ok)return false;if(!success)s.status=Status::ServiceFailure;return success;}
}
Bounds bounds(const Geometry& g) noexcept {
 const auto margin=signed_word(Word(g.bias)*2u);
 return {g.x,g.y,add(add(g.x,margin),g.width),add(add(g.y,margin),g.height)};
}
bool contains(const Bounds& b,Word bypass,Point parent,Point pointer) noexcept {
 if(bypass)return true;
 const auto x=subtract(pointer.x,parent.x),y=subtract(pointer.y,parent.y);
 return b.left<=x&&x<b.right&&b.top<=y&&y<b.bottom;
}
std::int32_t event_mask(std::uint16_t type,std::uint64_t mask) noexcept {
 if(((mask^0x3ffffu)&0x3ffffu)==0)return 1;
 if(!type)return 0;
 return signed_word(Word(mask&(std::uint64_t(1)<<((Word(type)-1)&63u))));
}
bool pointer_event(std::uint16_t type) noexcept {return (type>0&&type<12)||(type>13&&type<16);}
bool eligible(const Eligibility& e,std::uint16_t type) noexcept {
 return e.shown&&e.enabled&&event_mask(type,e.mask)&&e.on_screen&&!e.deleting;
}
Status dispatch_leaf(State& s,const Services& f,void* user,Id owner,Id widget,
 const Event& event,Point translation,bool capture_any,Output& out) noexcept {
 if(s.status!=Status::Ok)return s.status;
 if(s.busy){s.status=Status::ReentrantDispatch;return s.status;}
 if(!f.hit||!f.is_captured||!f.capture||!f.release||!f.redraw_widget||!f.redraw_owner||!f.queue_leave||!f.dispatch_event){s.status=Status::InvalidServices;return s.status;}
 s.busy=true;Guard guard{s};Output result;std::int64_t hit=0,value=0;bool captured=false;
 if(!accept(s,f.hit(user,widget,translation,event.pointer,hit)))return s.status;
 result.hit=signed_word(Word(hit));
 if(capture_any){
  if(!accept(s,f.is_captured(user,widget,value)))return s.status;
  if(!value){out=result;return Status::Ok;}
  captured=true;
 }
 if(!captured&&!hit){out=result;return Status::Ok;}
 if(event.type>=1&&event.type<=4){
  if((hit||captured)&&!accept(s,f.redraw_widget(user,widget)))return s.status;
 }else if(event.type>=5&&event.type<=7){
  if(!accept(s,f.capture(user,widget,value)))return s.status;
  if(!value){out=result;return Status::Ok;}
  if(!accept(s,f.redraw_widget(user,widget)))return s.status;
 }else if(event.type>=8&&event.type<=10){
  if(!accept(s,f.release(user,widget,value)))return s.status;
  if(!value){result.result=1;out=result;return Status::Ok;}
  if(!accept(s,f.redraw_owner(user,owner)))return s.status;
  if(!hit){
   result.released_outside=1;
   if(captured){if(!accept(s,f.queue_leave(user,owner,s.focused_child)))return s.status;s.focused_child=0;}
  }
 }
 if(!accept(s,f.dispatch_event(user,widget,event,translation,result.result)))return s.status;
 out=result;return Status::Ok;
}
}
