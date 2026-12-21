#include "context.hpp"
#include <cstring>

namespace eqoa::ntgui_context {
namespace {
std::int32_t signed_word(std::uint32_t u) noexcept {std::int32_t v;std::memcpy(&v,&u,4);return v;}
std::int32_t add(std::int32_t a,std::int32_t b) noexcept {return signed_word(std::uint32_t(a)+std::uint32_t(b));}
std::int32_t add(std::int32_t a,std::int32_t b,std::int32_t c) noexcept {return add(add(a,b),c);}
std::int32_t shift4(std::int32_t a) noexcept {
 const auto u=std::uint32_t(a);return signed_word((u>>4)|(a<0?0xf0000000u:0));
}
void order(std::int32_t& a,std::int32_t& b) noexcept {if(b<a){const auto t=a;a=b;b=t;}}
std::uint64_t field11(std::int32_t a) noexcept {return std::uint32_t(a)&2047u;}
}
Derived derive(const Geometry& g,const Parent& p) noexcept {
 Derived d;d.translation={add(p.translation.x,g.x,g.bias),add(p.translation.y,g.y,g.bias)};
 d.clip={d.translation.x,d.translation.y,add(d.translation.x,g.width),add(d.translation.y,g.height)};
 auto inherited=p.clip;order(inherited.left,inherited.right);order(inherited.top,inherited.bottom);
 order(d.clip.left,d.clip.right);order(d.clip.top,d.clip.bottom);
 if(d.clip.left<inherited.left)d.clip.left=inherited.left;
 if(d.clip.top<inherited.top)d.clip.top=inherited.top;
 if(inherited.right<d.clip.right)d.clip.right=inherited.right;
 if(inherited.bottom<d.clip.bottom)d.clip.bottom=inherited.bottom;
 d.visible=d.clip.left<d.clip.right&&d.clip.top<d.clip.bottom;
 return d;
}
void absolute_position(const Geometry& g,bool parent,bool callback,Point previous,Point& out) noexcept {
 if(!parent)out={0,0};
 else if(callback)out={add(previous.x,g.x,g.bias),add(previous.y,g.y,g.bias)};
}
Status packet(const Derived& d,std::int32_t width,std::int32_t height,
              std::uint32_t field,std::uint64_t old,Packet& out) noexcept {
 if(width<0||height<0||width>2048||height>2048||field>1)return Status::UnsupportedDisplay;
 Packet p;
 p.origin_x=(std::uint32_t(32768-(width/2)*16)-std::uint32_t(d.translation.x))&65535u;
 p.origin_y=(std::uint32_t(32768-(height/2)*16)-std::uint32_t(d.translation.y))&65535u;
 p.initial_scissor=old&0xf800f800f800f800ULL;
 if(d.visible)p.initial_scissor|=field11(shift4(d.clip.left))|
  (field11(add(shift4(d.clip.right),-1))<<16)|
  (field11(shift4(add(d.clip.top,7)))<<32)|
  (field11(add(shift4(add(d.clip.bottom,15)),-1))<<48);
 p.active_origin_y=(p.origin_y+(field?8:0))&65535u;
 const auto half=std::int32_t(field*8);
 p.active_scissor=(p.initial_scissor&0xf800f800ffffffffULL)|
  (field11(shift4(add(d.clip.top,half)))<<32)|
  (field11(add(shift4(add(d.clip.bottom,half,7)),-1))<<48);
 out=p;return Status::Ok;
}
}
