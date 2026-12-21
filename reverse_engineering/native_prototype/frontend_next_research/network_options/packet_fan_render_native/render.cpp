#include "render.hpp"
#include <cstring>
#include <limits>
namespace eqoa::ntgui_packet_fan_render {namespace {
bool span(const void*p,std::size_t n){return p&&n&&n<=std::numeric_limits<std::uintptr_t>::max()-reinterpret_cast<std::uintptr_t>(p);}
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool owned(State&s,const World&w,const Target&t){
 if(!w.regions||!w.count||w.count>128||!span(w.regions,w.count*sizeof(Region))||!span(t.data,t.bytes))return false;
 const void*p[]={&s,&w,&t,w.regions,t.data};const std::size_t n[]={sizeof s,sizeof w,sizeof t,w.count*sizeof(Region),t.bytes};
 for(unsigned i=0;i<5;++i)for(unsigned j=0;j<i;++j)if(overlap(p[i],n[i],p[j],n[j]))return false;
 for(std::size_t i=0;i<w.count;++i){const auto&r=w.regions[i];if(!span(r.data,r.bytes)||r.bytes>1048576||!r.address||(r.address&3)||r.address>=0x80000000u||r.bytes>0x80000000u-r.address)return false;
  for(unsigned k=0;k<5;++k)if(overlap(p[k],n[k],r.data,r.bytes))return false;
  for(std::size_t j=0;j<i;++j){const auto&q=w.regions[j];if(overlap(r.data,r.bytes,q.data,q.bytes)||(r.address<=q.address?q.address-r.address<r.bytes:r.address-q.address<q.bytes))return false;}
 }return true;
}
struct Work {
 State&s;const World&w;const Target&t;bool draw;Word budget=16384;
 bool okay()const{return s.status==Status::Ok;}
 bool fail(Status v,Word at){if(okay()){s.status=v;s.failed_at=at;}return false;}
 template<class T>T get(Id at){T value{};if(!okay())return value;if(at&(sizeof(T)-1)){fail(Status::UnmappedPacket,at);return value;}for(std::size_t i=0;i<w.count;++i){const auto&r=w.regions[i];if(at>=r.address&&at-r.address<=r.bytes&&sizeof(T)<=r.bytes-(at-r.address)){std::memcpy(&value,r.data+at-r.address,sizeof(T));return value;}}fail(Status::UnmappedPacket,at);return value;}
 bool step(Id at){return budget--?true:fail(Status::TraversalLimit,at);}
 bool context()const{const auto&c=s.context;return c.origin_x16<=65535&&c.origin_y16<=65535&&c.left<2048&&c.top<2048&&c.right<2048&&c.bottom<2048&&c.frame_psm==0&&c.frame_mask==0&&c.colclamp==1&&c.pabe==0&&c.fba==0&&c.dthe==0&&c.test==0xd&&c.alpha==0x8000000044ull&&c.primitive==0x14d;}
 bool vertex(Value value,Id at){
  if(!s.primitive)return fail(Status::UnsupportedPrimitive,at);if(!context())return fail(Status::UnsupportedContext,at);
  network_pane::Vertex v;v.x16=std::uint16_t(value);v.y16=std::uint16_t(value>>16);for(unsigned i=0;i<4;++i)v.color.c[i]=std::uint8_t(s.rgbaq>>(i*8));
  if(s.vertices<2){s.previous[s.vertices++]=v;return true;}
  network_pane::Fan fan{};fan.vertex[0]=s.previous[0];fan.vertex[1]=s.previous[1];fan.vertex[2]=v;
  if(!(s.primitive&8))for(unsigned i=0;i<3;++i)fan.vertex[i].color=v.color;
  for(unsigned i=3;i<13;++i)fan.vertex[i]=fan.vertex[0];fan.vertex[13]=fan.vertex[1];
  const auto&a=fan.vertex[0];const auto&b=fan.vertex[1];const auto&c=fan.vertex[2];
  const auto area=std::int64_t(std::int32_t(b.x16)-a.x16)*(std::int32_t(c.y16)-a.y16)-std::int64_t(std::int32_t(b.y16)-a.y16)*(std::int32_t(c.x16)-a.x16);
  ++s.triangles;if(!area)++s.degenerate;
  if(draw){const auto r=network_pane::draw(fan,s.context,t);if(r.status!=network_pane::Status::Ok)return fail(Status::RasterFailure,at);s.pixels+=r.pixels_written;}
  if((s.primitive&7u)==4)s.previous[0]=s.previous[1];s.previous[1]=v;return true;
 }
 bool reg(Id at){
  const Value value=get<Value>(at),address=get<Value>(at+8);if(!okay())return false;if(address>255)return fail(Status::UnsupportedRegister,at+8);++s.registers;
  // GS A+D dispatch masks ADDR to seven bits, including original flagged IDs.
  switch(Word(address)&127u){
   case 0:if(value!=0x144&&value!=0x14c&&value!=0x544&&value!=0x54c&&value!=0x145&&value!=0x14d&&value!=0x545&&value!=0x54d)return fail(Status::UnsupportedPrimitive,at);s.primitive=Word(value);s.vertices=0;return true;
   case 1:s.rgbaq=value;return true;
   case 5:return vertex(value,at);
   case 8:s.clamp=value;return true; // Texture disabled by every admitted PRIM.
   case 0x18:if(value&~0x0000ffff0000ffffull)return fail(Status::UnsupportedContext,at);s.context.origin_x16=Word(value)&65535;s.context.origin_y16=Word(value>>32)&65535;return true;
   case 0x40:s.context.left=Word(value)&2047;s.context.right=Word(value>>16)&2047;s.context.top=Word(value>>32)&2047;s.context.bottom=Word(value>>48)&2047;return true;
   case 0x42:s.context.alpha=value;return true;
   case 0x47:s.context.test=value;return true;
   case 0x49:if(value>1)return fail(Status::UnsupportedContext,at);s.context.pabe=Word(value);return true;
   case 0x4a:if(value>1)return fail(Status::UnsupportedContext,at);s.context.fba=Word(value);return true;
   default:return fail(Status::UnsupportedRegister,at+8);
  }
 }
 bool packet(Id at){
  const Word header=get<Word>(at),qwc=header&65535u;const Word address=get<Word>(at+4),nop=get<Word>(at+8),direct=get<Word>(at+12);
  if(!okay())return false;if(header!=(0x10000000u|qwc)||!qwc||address||nop||direct!=(0x50000000u|qwc))return fail(Status::UnsupportedDMA,at);
  Id cursor=at+16;Word left=qwc;
  while(left){if(!step(cursor))return false;const Value tag=get<Value>(cursor),regs=get<Value>(cursor+8);if(!okay())return false;const Word loops=Word(tag)&32767u;
   if(!loops||tag!=(0x1000000000008000ull|loops)||regs!=14||loops>=left)return fail(Status::UnsupportedGIF,cursor);
   ++s.gif_tags;cursor+=16;left-=1+loops;
   for(Word i=0;i<loops;++i){if(!step(cursor)||!reg(cursor))return false;cursor+=16;}
  }
  if(get<Value>(cursor)!=0x60000000ull||get<Value>(cursor+8)!=0)return okay()?fail(Status::UnsupportedDMA,cursor):false;
  return okay();
 }
 bool queue(Id cursor){
  if(!context())return fail(Status::UnsupportedContext,cursor);
  for(unsigned calls=0;calls<2048;++calls){if(!step(cursor))return false;const Word tag=get<Word>(cursor),address=get<Word>(cursor+4);const Value rest=get<Value>(cursor+8);if(!okay())return false;
   if(tag==0x70000000u&&!address&&!rest)return true;
   if(tag!=0x50000000u||!address||(address&15)||address>=0x10000000u||rest)return fail(Status::UnsupportedDMA,cursor);
   ++s.calls;if(!packet(address))return false;cursor+=16;
  }return fail(Status::TraversalLimit,cursor);
 }
};
}
Status consume(State&s,const World&w,Id queue,const Target&t) noexcept{
 if(!owned(s,w,t))return Status::InvalidOwnership;if(s.status!=Status::Ok)return s.status;
 if(!t.width||!t.height||t.width>2048||t.height>2048||t.stride_bytes<Value(t.width)*4||Value(t.height-1)*t.stride_bytes+Value(t.width)*4>t.bytes){s.status=Status::InvalidTarget;s.failed_at=queue;return s.status;}
 State candidate=s;Work validate{candidate,w,t,false};if(!validate.queue(queue)){s.status=candidate.status;s.failed_at=candidate.failed_at;return s.status;}
 Work render{s,w,t,true};render.queue(queue);return s.status;
}
}
