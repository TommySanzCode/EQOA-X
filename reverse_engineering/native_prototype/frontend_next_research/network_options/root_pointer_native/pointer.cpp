#include "pointer.hpp"
#include <cstdint>
#include <cstddef>
namespace eqoa::ntgui_pointer {
namespace {
using Record=ntgui_hierarchy::Record;
std::int64_t signed_word(Word v) noexcept {return v&0x80000000u?std::int64_t(v)-0x100000000ll:v;}
bool overlaps(const void* a,std::size_t an,const void* b,std::size_t bn) noexcept {
 const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);
 return x<=y?y-x<an:x-y<bn;
}
Record* append(Queue& q,Word type,Word clock) noexcept {
 if(q.count==100)return nullptr;
 Record& r=q.records[q.tail];r.words[0]=(r.words[0]&0xffff0000u)|type;
 r.words[2]=clock;r.words[3]=clock&0x80000000u?0xffffffffu:0;r.words[4]=0;
 ++q.count;q.tail=q.tail==99?0:q.tail+1;return &r;
}
void position(Queue& q,Record& r,const State& s) noexcept {
 q.x=r.words[5]=s.x;q.y=r.words[6]=s.y;q.extra=r.words[7]=0;
}
void movement(State& s,Queue& q,Word clock) noexcept {
 if(!s.queue_buttons){if(auto* r=append(q,1,clock))position(q,*r,s);return;}
 for(Word i=0;i<3;++i)if(s.queue_buttons&(1u<<i)){
  auto* r=append(q,2+i,clock);if(!r)return;position(q,*r,s);
 }
}
void edge(State& s,Queue& q,Word clock,Word mask,bool pressed) noexcept {
 Record* last=nullptr;
 for(Word i=0;i<3;++i)if(mask&(1u<<i)){
  last=append(q,(pressed?5u:8u)+i,clock);if(!last)return;
 }
 if(!last)return;
 position(q,*last,s);last->words[8]=mask;
 if(pressed)s.queue_buttons|=mask;else s.queue_buttons&=~mask;
}
Word clamp(Word value,Word size) noexcept {
 if(signed_word(value)<0)return 0;
 return signed_word(value)>=signed_word(size)?size-1:value;
}
}
void accumulate(State& s,Packet p) noexcept {s.dx+=p.dx;s.dy+=p.dy;s.wheel+=p.wheel;s.buttons=p.buttons;}
Status produce(State& s,Queue& q,Word clock) noexcept {
 if(q.head>=100||q.tail>=100||q.count>100||overlaps(&s,sizeof(s),&q,sizeof(q)))return Status::InvalidStorage;
 if(s.dx||s.dy){s.x=clamp(s.x+s.dx,s.width);s.y=clamp(s.y+s.dy,s.height);movement(s,q,clock);}
 const Word change=s.previous_buttons^s.buttons;
 if(change&s.buttons)edge(s,q,clock,change&s.buttons,true);
 if(change&s.previous_buttons)edge(s,q,clock,change&s.previous_buttons,false);
 if(s.previous_wheel!=s.wheel){
  if(auto* r=append(q,11,clock)){position(q,*r,s);s.queue_wheel=r->words[8]=s.wheel;}
  s.previous_wheel=s.wheel;
 }
 s.dx=0;s.dy=0;s.wheel=0;s.previous_buttons=s.buttons;return Status::Ok;
}
}
