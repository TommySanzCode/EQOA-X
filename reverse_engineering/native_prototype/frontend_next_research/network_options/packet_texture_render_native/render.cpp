#include "render.hpp"
#include "../background_raster_v2/raster.hpp"
#include <cstring>
#include <limits>
namespace eqoa::ntgui_packet_texture_render {namespace {
bool span(const void*p,std::size_t n){return p&&n&&n<=std::numeric_limits<std::uintptr_t>::max()-reinterpret_cast<std::uintptr_t>(p);}
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool logical(Id a,std::size_t an,Id b,std::size_t bn){return a<=b?b-a<an:a-b<bn;}
bool owned(State&s,const World&w,const Images&i,const Storage&v,const Target&t){
 if(!w.count||w.count>128||!span(w.regions,w.count*sizeof(Region))||i.count>128||
    (i.count&&!span(i.regions,i.count*sizeof(Source)))||!span(t.data,t.bytes))return false;
 const Memory m[]={v.vram,v.resident,v.scratch_vram,v.scratch_resident};
 if(m[0].bytes!=VramBytes||m[1].bytes!=ResidentBytes||m[2].bytes!=VramBytes||m[3].bytes!=ResidentBytes)return false;
 const void*p[]={&s,&w,&i,&v,&t,w.regions,i.regions,t.data,m[0].data,m[1].data,m[2].data,m[3].data};
 const std::size_t n[]={sizeof s,sizeof w,sizeof i,sizeof v,sizeof t,w.count*sizeof(Region),i.count*sizeof(Source),t.bytes,m[0].bytes,m[1].bytes,m[2].bytes,m[3].bytes};
 for(unsigned a=0;a<12;++a){if(n[a]&&!span(p[a],n[a]))return false;for(unsigned b=0;b<a;++b)if(n[a]&&n[b]&&overlap(p[a],n[a],p[b],n[b]))return false;}
 for(std::size_t a=0;a<w.count;++a){const auto&r=w.regions[a];
  if(!span(r.data,r.bytes)||r.bytes>1048576||!r.address||(r.address&3)||r.address>=0x80000000u||r.bytes>0x80000000u-r.address)return false;
  for(unsigned k=0;k<12;++k)if(n[k]&&overlap(p[k],n[k],r.data,r.bytes))return false;
  for(std::size_t b=0;b<a;++b){const auto&q=w.regions[b];if(overlap(r.data,r.bytes,q.data,q.bytes)||logical(r.address,r.bytes,q.address,q.bytes))return false;}
 }
 for(std::size_t a=0;a<i.count;++a){const auto&r=i.regions[a];
  if(!span(r.data,r.bytes)||r.bytes>VramBytes||!r.address||(r.address&15)||r.address>=0x10000000u||r.bytes>0x10000000u-r.address)return false;
  for(unsigned k=0;k<12;++k)if(n[k]&&overlap(p[k],n[k],r.data,r.bytes))return false;
  for(std::size_t b=0;b<a;++b){const auto&q=i.regions[b];if(overlap(r.data,r.bytes,q.data,q.bytes)||logical(r.address,r.bytes,q.address,q.bytes))return false;}
  for(std::size_t b=0;b<w.count;++b){const auto&q=w.regions[b];if(overlap(r.data,r.bytes,q.data,q.bytes)||logical(r.address,r.bytes,q.address,q.bytes))return false;}
 }return true;
}
std::int64_t floor_div(std::int64_t n,std::int64_t d){const auto q=n/d,r=n%d;return q-(r<0);}
struct Point {std::int32_t x,y;};
std::int64_t edge(Point a,Point b,Point p){return std::int64_t(b.x-a.x)*(p.y-a.y)-std::int64_t(b.y-a.y)*(p.x-a.x);}
bool top_left(Point a,Point b){return b.y<a.y||(b.y==a.y&&b.x>a.x);}
std::int32_t min3(std::int32_t a,std::int32_t b,std::int32_t c){return a<b?(a<c?a:c):(b<c?b:c);}
std::int32_t max3(std::int32_t a,std::int32_t b,std::int32_t c){return a>b?(a>c?a:c):(b>c?b:c);}
std::int32_t bound(std::int32_t a,std::int32_t lo,std::int32_t hi){return a<lo?lo:a>hi?hi:a;}
using Color=network_background_raster_v2::Color;
struct Work {
 State&s;const World&w;const Images&images;const Target&t;Memory vram,resident;bool draw;
 Word budget=1048576,gif_registers=0,image_qwords=0;
 bool okay()const{return s.status==Status::Ok;}
 bool fail(Status v,Word at){if(okay()){s.status=v;s.failed_at=at;}return false;}
 bool step(Id at){return budget--?true:fail(Status::TraversalLimit,at);}
 template<class T>T get(Id at){T value{};if(!okay())return value;if(at&(sizeof(T)-1)){fail(Status::UnmappedPacket,at);return value;}for(std::size_t i=0;i<w.count;++i){const auto&r=w.regions[i];if(at>=r.address&&at-r.address<=r.bytes&&sizeof(T)<=r.bytes-(at-r.address)){std::memcpy(&value,r.data+at-r.address,sizeof(T));return value;}}fail(Status::UnmappedPacket,at);return value;}
 bool context()const{const auto&c=s.context;return c.origin_x16<=65535&&c.origin_y16<=65535&&c.left<2048&&c.top<2048&&c.right<2048&&c.bottom<2048&&c.frame_psm==0&&c.frame_mask==0&&c.colclamp==1&&c.pabe==0&&c.fba==0&&c.dthe==0&&c.test==0xd&&c.alpha==0x8000000044ull&&c.primitive==0x14d;}
 bool texture(Id at){
  // No palette, mipmap, perspective, region repeat, or unstated texture cache.
  const auto tex=s.texture0;const Word psm=Word(tex>>20)&63,tw=Word(tex>>26)&15,th=Word(tex>>30)&15;
  if(psm||tw>10||th>10||!((tex>>14)&63)||((tex>>34)&7)!=1||
     (s.texture1&0xffffffffull)!=0x61||((s.clamp&3)>1)||(((s.clamp>>2)&3)>1))return fail(Status::UnsupportedTexture,at);
  return true;
 }
 bool tap(Word x,Word y,Color&c,Id at){
  const Word pos=address32(Word(s.texture0)&16383,Word(s.texture0>>14)&63,x,y);
  if(!(resident.data[pos>>3]&(1u<<(pos&7))))return fail(Status::UnresidentTextureTap,at);
  std::memcpy(c.c,vram.data+std::size_t(pos)*4,4);++s.texture_taps;return true;
 }
 Word coord(std::int64_t x,Word dimension,Word mode){return mode?Word(x<0?0:x>=dimension?dimension-1:x):Word(x)&(dimension-1);}
 bool sample(std::int64_t u,std::int64_t v,Color&out,Id at){
  const Word width=1u<<(Word(s.texture0>>26)&15),height=1u<<(Word(s.texture0>>30)&15);
  const Word sx=Word(s.clamp)&3,sy=Word(s.clamp>>2)&3;
  // MMAG/MMIN are both linear in the admitted original material. The4-bit
  // fraction and signed floor lerps are checked against the pinned GS model.
  u-=32768;v-=32768;const auto x=floor_div(u,65536),y=floor_div(v,65536);
  const Word fx=Word((u-x*65536)/4096),fy=Word((v-y*65536)/4096);
  const auto x0=coord(x,width,sx),x1=coord(x+1,width,sx),y0=coord(y,height,sy),y1=coord(y+1,height,sy);
  Color a,b,c,d;if(!tap(x0,y0,a,at))return false;b=a;c=a;d=a;
  // Zero-weight taps do not contribute. Never substitute zero for a missing
  // contributing texel, even when the final modulated alpha is zero.
  if(fx&&!tap(x1,y0,b,at))return false;
  if(fy){if(!tap(x0,y1,c,at))return false;d=c;if(fx&&!tap(x1,y1,d,at))return false;}
  for(unsigned k=0;k<4;++k){const auto top=a.c[k]+floor_div((std::int64_t(b.c[k])-a.c[k])*fx,16),bottom=c.c[k]+floor_div((std::int64_t(d.c[k])-c.c[k])*fx,16);out.c[k]=std::uint8_t(top+floor_div((bottom-top)*fy,16));}return true;
 }
 bool triangle(const Vertex&va,const Vertex&vb0,const Vertex&vc0,Id at){
  const Vertex*vb=&vb0,*vc=&vc0;const auto&ctx=s.context;
  const Point a{std::int32_t(va.base.x16)-std::int32_t(ctx.origin_x16),std::int32_t(va.base.y16)-std::int32_t(ctx.origin_y16)};
  Point b{std::int32_t(vb->base.x16)-std::int32_t(ctx.origin_x16),std::int32_t(vb->base.y16)-std::int32_t(ctx.origin_y16)},c{std::int32_t(vc->base.x16)-std::int32_t(ctx.origin_x16),std::int32_t(vc->base.y16)-std::int32_t(ctx.origin_y16)};
  auto area=edge(a,b,c);++s.triangles;if(!area){++s.degenerate;return true;}
  if(area<0){const auto*tmp=vb;vb=vc;vc=tmp;const auto p=b;b=c;c=p;area=-area;}
  if(ctx.left>ctx.right||ctx.top>ctx.bottom)return true;
  const auto left=bound(std::int32_t(-floor_div(-std::int64_t(min3(a.x,b.x,c.x)),16)),std::int32_t(ctx.left),std::int32_t(t.width));
  const auto top=bound(std::int32_t(-floor_div(-std::int64_t(min3(a.y,b.y,c.y)),16)),std::int32_t(ctx.top),std::int32_t(t.height));
  const auto right=bound(std::int32_t(floor_div(max3(a.x,b.x,c.x),16)),-1,std::int32_t(ctx.right<t.width?ctx.right:t.width-1));
  const auto bottom=bound(std::int32_t(floor_div(max3(a.y,b.y,c.y),16)),-1,std::int32_t(ctx.bottom<t.height?ctx.bottom:t.height-1));
  const bool ea=top_left(b,c),eb=top_left(c,a),ec=top_left(a,b);
  for(auto y=top;y<=bottom;++y)for(auto x=left;x<=right;++x){
   const Point p{x*16,y*16};const auto wa=edge(b,c,p),wb=edge(c,a,p),wc=edge(a,b,p);
   if(wa<0||(!wa&&!ea)||wb<0||(!wb&&!eb)||wc<0||(!wc&&!ec))continue;
   Color tex,current;
   const auto u=(std::int64_t(va.u)*4096*wa+std::int64_t(vb->u)*4096*wb+std::int64_t(vc->u)*4096*wc)/area;
   const auto v=(std::int64_t(va.v)*4096*wa+std::int64_t(vb->v)*4096*wb+std::int64_t(vc->v)*4096*wc)/area;
   if(!sample(u,v,tex,at))return false;++s.covered_pixels;
   for(unsigned k=0;k<4;++k)current.c[k]=std::uint8_t((std::int64_t(va.base.color.c[k])*wa+std::int64_t(vb->base.color.c[k])*wb+std::int64_t(vc->base.color.c[k])*wc)/area);
   if(!draw||!tex.c[3]||!current.c[3])continue;
   auto*dst=t.data+std::size_t(y)*t.stride_bytes+std::size_t(x)*4;Color old;std::memcpy(old.c,dst,4);
   const auto result=network_background_raster_v2::shade(tex,current,old);
   if(Word(tex.c[3])*current.c[3]/128){std::memcpy(dst,result.c,4);++s.pixels;}
  }return true;
 }
 bool vertex(Value value,Id at){
  if(!s.primitive)return fail(Status::UnsupportedPrimitive,at);if(!context())return fail(Status::UnsupportedContext,at);
  Vertex v;v.base.x16=std::uint16_t(value);v.base.y16=std::uint16_t(value>>16);for(unsigned i=0;i<4;++i)v.base.color.c[i]=std::uint8_t(s.rgbaq>>(i*8));v.u=Word(s.uv)&16383;v.v=Word(s.uv>>16)&16383;
  if(s.primitive&16){if(!texture(at))return false;}
  if(s.vertices<2){s.previous[s.vertices++]=v;return true;}
  Vertex a=s.previous[0],b=s.previous[1];if(!(s.primitive&8)){a.base.color=v.base.color;b.base.color=v.base.color;}
  if(s.primitive&16){if(!triangle(a,b,v,at))return false;}
  else {
   network_pane::Fan fan{};fan.vertex[0]=a.base;fan.vertex[1]=b.base;fan.vertex[2]=v.base;for(unsigned i=3;i<13;++i)fan.vertex[i]=fan.vertex[0];fan.vertex[13]=fan.vertex[1];
   const auto area=std::int64_t(std::int32_t(b.base.x16)-a.base.x16)*(std::int32_t(v.base.y16)-a.base.y16)-std::int64_t(std::int32_t(b.base.y16)-a.base.y16)*(std::int32_t(v.base.x16)-a.base.x16);++s.triangles;if(!area)++s.degenerate;
   if(draw){const auto r=network_pane::draw(fan,ctx(),t);if(r.status!=network_pane::Status::Ok)return fail(Status::RasterFailure,at);s.pixels+=r.pixels_written;}
  }
  if((s.primitive&7u)==4)s.previous[0]=s.previous[1];s.previous[1]=v;return true;
 }
 const network_pane::Context&ctx()const{return s.context;}
 bool transfer(Id at){
  const Word w0=Word(s.trxreg)&4095,h=Word(s.trxreg>>32)&4095,x=Word(s.trxpos>>32)&2047,y=Word(s.trxpos>>48)&2047;
  if(s.transfer_done!=s.transfer_words||!w0||!h||w0>2048||h>2048||Value(w0)*h>1048576||x+w0>2048||y+h>2048||((s.bitbltbuf>>56)&63)||!((s.bitbltbuf>>48)&63)||((s.trxpos>>59)&3))return fail(Status::UnsupportedTransfer,at);
  s.transfer_words=w0*h;s.transfer_done=0;++s.uploads;return true;
 }
 bool reg(Id at){
  const Value value=get<Value>(at),address=get<Value>(at+8);if(!okay())return false;if(address>255)return fail(Status::UnsupportedRegister,at+8);++s.registers;
  switch(Word(address)&127u){
   case 0:if(value!=0x144&&value!=0x14c&&value!=0x544&&value!=0x54c&&value!=0x145&&value!=0x14d&&value!=0x545&&value!=0x54d&&value!=0x154&&value!=0x15c&&value!=0x155&&value!=0x15d)return fail(Status::UnsupportedPrimitive,at);s.primitive=Word(value);s.vertices=0;return true;
   case 1:s.rgbaq=value;return true;
   case 3:s.uv=value;return true;
   case 5:return vertex(value,at);
   case 6:s.texture0=value;return true;
   case 8:s.clamp=value;return true;
   case 0x14:s.texture1=value;return true;
   case 0x18:if(value&~0x0000ffff0000ffffull)return fail(Status::UnsupportedContext,at);s.context.origin_x16=Word(value)&65535;s.context.origin_y16=Word(value>>32)&65535;return true;
   case 0x3f:return value==0?true:fail(Status::UnsupportedContext,at);
   case 0x40:s.context.left=Word(value)&2047;s.context.right=Word(value>>16)&2047;s.context.top=Word(value>>32)&2047;s.context.bottom=Word(value>>48)&2047;return true;
   case 0x42:s.context.alpha=value;return true;
   case 0x47:s.context.test=value;return true;
   case 0x49:if(value>1)return fail(Status::UnsupportedContext,at);s.context.pabe=Word(value);return true;
   case 0x4a:if(value>1)return fail(Status::UnsupportedContext,at);s.context.fba=Word(value);return true;
   case 0x50:s.bitbltbuf=value;return true;
   case 0x51:s.trxpos=value;return true;
   case 0x52:s.trxreg=value;return true;
   case 0x53:return value==0?transfer(at):fail(Status::UnsupportedTransfer,at);
   default:return fail(Status::UnsupportedRegister,at+8);
  }
 }
 bool image(const std::uint8_t*p,Id at){
  if(!s.transfer_words||s.transfer_done>s.transfer_words||s.transfer_words-s.transfer_done<4)return fail(Status::IncompleteTransfer,at);
  const Word width=Word(s.trxreg)&4095,x=Word(s.trxpos>>32)&2047,y=Word(s.trxpos>>48)&2047;
  for(unsigned k=0;k<4;++k){const Word n=s.transfer_done++,pos=address32(Word(s.bitbltbuf>>32)&16383,Word(s.bitbltbuf>>48)&63,x+n%width,y+n/width);std::memcpy(vram.data+std::size_t(pos)*4,p+k*4,4);resident.data[pos>>3]|=std::uint8_t(1u<<(pos&7));++s.uploaded_pixels;}
  --image_qwords;return true;
 }
 bool chunk(Id cursor,Word count,bool external){
  const std::uint8_t*bytes=nullptr;
  if(external){for(std::size_t i=0;i<images.count;++i){const auto&r=images.regions[i];if(cursor>=r.address&&cursor-r.address<=r.bytes&&Value(count)*16<=r.bytes-(cursor-r.address)){bytes=r.data+cursor-r.address;break;}}if(!bytes)return fail(Status::UnmappedImage,cursor);}
  for(Word i=0;i<count;++i,cursor+=16){if(!step(cursor))return false;
   if(image_qwords){std::uint8_t inline_bytes[16];if(!external){const Value lo=get<Value>(cursor),hi=get<Value>(cursor+8);if(!okay())return false;std::memcpy(inline_bytes,&lo,8);std::memcpy(inline_bytes+8,&hi,8);}if(!image(external?bytes+i*16:inline_bytes,cursor))return false;continue;}
   if(external)return fail(Status::UnsupportedGIF,cursor);
   if(gif_registers){if(!reg(cursor))return false;--gif_registers;continue;}
   const Value tag=get<Value>(cursor),regs=get<Value>(cursor+8);if(!okay())return false;const Word loops=Word(tag)&32767u;
   if(!loops)return fail(Status::UnsupportedGIF,cursor);++s.gif_tags;
   if(tag==(0x1000000000008000ull|loops)&&regs==14)gif_registers=loops;
   else if(tag==(0x0800000000008000ull|loops)&&regs==0){if(!s.transfer_words||Value(loops)*4>s.transfer_words-s.transfer_done)return fail(Status::IncompleteTransfer,cursor);image_qwords=loops;}
   else return fail(Status::UnsupportedGIF,cursor);
  }return true;
 }
 bool packet(Id cursor){
  for(unsigned blocks=0;blocks<2048;++blocks){if(!step(cursor))return false;const Word header=get<Word>(cursor),qwc=header&65535u,address=get<Word>(cursor+4),nop=get<Word>(cursor+8),direct=get<Word>(cursor+12);if(!okay())return false;
   if(header==0x60000000u&&!address&&!nop&&!direct){if(gif_registers||image_qwords||s.transfer_done!=s.transfer_words)return fail(Status::IncompleteTransfer,cursor);return true;}
   if(!qwc||nop||direct!=(0x50000000u|qwc))return fail(Status::UnsupportedDMA,cursor);
   if(header==(0x10000000u|qwc)&&!address){if(!chunk(cursor+16,qwc,false))return false;cursor+=16+qwc*16;}
   else if(header==(0x30000000u|qwc)&&address&&!(address&15)&&address<0x10000000u){if(!chunk(address,qwc,true))return false;cursor+=16;}
   else return fail(Status::UnsupportedDMA,cursor);
  }return fail(Status::TraversalLimit,cursor);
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
Word address32(Word base,Word pitch,Word x,Word y) noexcept{
 const Word block=((x>>3)&1)|(((y>>3)&1)<<1)|(((x>>4)&1)<<2)|(((y>>4)&1)<<3)|(((x>>5)&1)<<4);
 const Word column=(x&1)|((y&1)<<1)|(((x>>1)&1)<<2)|(((x>>2)&1)<<3)|(((y>>1)&1)<<4)|(((y>>2)&1)<<5);
 return (base*64+((y>>5)*pitch+(x>>6))*2048+block*64+column)&1048575u;
}
Status consume(State&s,const World&w,Id queue,const Images&i,const Storage&v,const Target&t) noexcept{
 if(!owned(s,w,i,v,t))return Status::InvalidOwnership;if(s.status!=Status::Ok)return s.status;
 if(!t.width||!t.height||t.width>2048||t.height>2048||t.stride_bytes<Value(t.width)*4||Value(t.height-1)*t.stride_bytes+Value(t.width)*4>t.bytes){s.status=Status::InvalidTarget;s.failed_at=queue;return s.status;}
 std::memcpy(v.scratch_vram.data,v.vram.data,VramBytes);std::memcpy(v.scratch_resident.data,v.resident.data,ResidentBytes);
 State candidate=s;Work validate{candidate,w,i,t,v.scratch_vram,v.scratch_resident,false};if(!validate.queue(queue)){s.status=candidate.status;s.failed_at=candidate.failed_at;return s.status;}
 Work render{s,w,i,t,v.vram,v.resident,true};render.queue(queue);return s.status;
}
}
