#include "packets.hpp"
#include "../widget_packets_native/metadata.hpp"
namespace eqoa::ntgui_extended_packets { namespace {
#include "shared_helpers.inc"
void header(std::uint8_t*p,Word count)noexcept{write(p,0x10000000U|count);write(p+4,0);write(p+8,0);write(p+12,0x50000000U|count);}
void end_tag(std::uint8_t*p)noexcept{write(p,0x60000000);write(p+4,0);write(p+8,0);write(p+12,0);}
void copy(std::uint8_t*to,const std::uint8_t*from,unsigned bytes)noexcept{for(unsigned i=0;i<bytes;++i)to[i]=from[i];}
bool composite(Storage&s,const Services&v,std::uint8_t*p,Display d)noexcept{
 auto*q=p+read(p+0x4ec)*0xa0;tag(q+0x640,2);
 if(!ad(s,v,q+0x650,0x98)||!ad(s,v,q+0x660,0xc0))return false;
 copy(q+0x690,q+0x640,0x30);
 tag(p+0x780,2);if(!ad(s,v,p+0x790,0x98)||!ad(s,v,p+0x7a0,0xc0))return false;
 // SRA is signed floor; all subsequent arithmetic is low-word wrapping.
 const Word halfw=(d.width>>1)|(d.width&0x80000000U),halfh=(d.height>>1)|(d.height&0x80000000U);
 const auto scissor=(std::uint64_t((d.width-1)&0x7ff)<<16)|(std::uint64_t((d.height-1)&0x7ff)<<48);
 // Both original no-field A+D values have just been initialized to zero.
 write(p+0x7a0,scissor,8);write(p+0x790,(0x800U-halfw)<<4,2);write(p+0x794,(0x800U-halfh)<<4,2);
 header(p+0x630,3);end_tag(p+0x670);
 copy(p+0x680,p+0x630,0x50);copy(p+0x720,p+0x680,0x50);copy(p+0x6d0,p+0x720,0x50);
 header(p+0x770,3);end_tag(p+0x7b0);copy(p+0x7c0,p+0x770,0x50);return true;
}
bool prim(Storage&s,const Services&v,std::uint8_t*p,Word kind,Word setting)noexcept{
 const Field fields[]={{0x9b,kind},{0x9c,1},{0x9d,0},{0x9e,0},{0x9f,setting},{0xa0,0},{0xa1,1},{0xa2,s.state->context},{0x67,0}};
 return emit(s,v,p,0,fields);
}
bool pairs(Storage&s,const Services&v,std::uint8_t*p,unsigned count)noexcept{
 for(unsigned i=0;i<count;++i)if(!ad(s,v,p+i*0x20,1)||!ad(s,v,p+i*0x20+0x10,5))return false;
 return true;
}
bool pane(Storage&s,const Services&v,std::uint8_t*p)noexcept{
 //167340: the first fan uses the ordinary Core material at+5dc.
 tag(p+0x920,0x21);
 if(!emit(s,v,p+0x930,0xc7,test)||!emit(s,v,p+0x940,0x88,clamp)||!emit(s,v,p+0x950,0xc2,alpha)||!emit(s,v,p+0x960,0x49,fba)||!prim(s,v,p+0x970,5,read(p+0x5dc))||!pairs(s,v,p+0x980,14))return false;
 //167540: three copied fan packets retain all original packet contents.
 tag(p+0xb40,0x19);if(!prim(s,v,p+0xb50,5,read(p+0x5dc))||!pairs(s,v,p+0xb60,12))return false;
 copy(p+0x1020,p+0xb40,0x1a0);copy(p+0xe80,p+0x1020,0x1a0);copy(p+0xce0,p+0xe80,0x1a0);
 header(p+0x910,0x8a);end_tag(p+0x11c0);copy(p+0x11d0,p+0x910,0x8c0);
 //167710: the separate Pane material is+910+55d4 =+5ee4.
 tag(p+0x1aa0,0x25);if(!prim(s,v,p+0x1ab0,4,read(p+0x5ee4))||!pairs(s,v,p+0x1ac0,18))return false;
 copy(p+0x1d00,p+0x1aa0,0x260);copy(p+0x1f60,p+0x1d00,0x260);
 //These pre-header copies are real source effects, even though overwritten
 //later on successful completion. Retain them in the source order.
 copy(p+0x4610,p+0x1a90,0x740);copy(p+0x3790,p+0x4610,0x740);copy(p+0x2910,p+0x3790,0x740);
 header(p+0x1a90,0x72);end_tag(p+0x21c0);
 copy(p+0x21d0,p+0x1a90,0x740);copy(p+0x4d50,p+0x1a90,0x740);copy(p+0x4610,p+0x4d50,0x740);copy(p+0x3ed0,p+0x4610,0x740);copy(p+0x3790,p+0x3ed0,0x740);copy(p+0x3050,p+0x3790,0x740);copy(p+0x2910,p+0x3050,0x740);
 //16798c: source copies a constant24-byte record to local stack, then
 //never consumes it. All observable register and object writes follow here.
 tag(p+0x54a0,0x11);if(!prim(s,v,p+0x54b0,4,read(p+0x5ee4))||!pairs(s,v,p+0x54c0,8))return false;
 copy(p+0x5720,p+0x54a0,0x120);copy(p+0x59a0,p+0x5720,0x120);copy(p+0x5c20,p+0x59a0,0x120);
 header(p+0x5490,0x12);end_tag(p+0x55c0);
 copy(p+0x55d0,p+0x5490,0x140);copy(p+0x5d50,p+0x5490,0x140);copy(p+0x5c10,p+0x5d50,0x140);copy(p+0x5ad0,p+0x5c10,0x140);copy(p+0x5990,p+0x5ad0,0x140);copy(p+0x5850,p+0x5990,0x140);copy(p+0x5710,p+0x5850,0x140);return true;
}
}
Status initialize(Storage&s,const Services&v,Word entry,Object o,Display d)noexcept{
 const auto validation=valid(s,v,o,entry);if(validation!=Status::Ok)return validation;
 s.state->busy=true;
 if(entry==0x150200)composite(s,v,o.data,d);
 else {if(entry==0x1669b0)write(o.data+0x4d0,0);pane(s,v,o.data);}
 s.state->busy=false;return s.state->status;
}
}
