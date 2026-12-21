#include "packets.hpp"
#include "../widget_packets_native/metadata.hpp"
#include <cstring>
#include <initializer_list>
namespace eqoa::ntgui_bitmap_packets {namespace {
Word read(const std::uint8_t*p,unsigned n=4){Word v=0;for(unsigned i=0;i<n;++i)v|=Word(p[i])<<(8*i);return v;}
void write(std::uint8_t*p,std::uint64_t v,unsigned n=4){for(unsigned i=0;i<n;++i)p[i]=std::uint8_t(v>>(8*i));}
bool span(const void*p,std::size_t n){return p&&n&&std::uintptr_t(p)<=UINTPTR_MAX-n;}
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){auto x=std::uintptr_t(a),y=std::uintptr_t(b);return x<=y?y-x<an:x-y<bn;}
Status fail(Storage&s,Status status){if(s.state&&s.state->status==Status::Ok)s.state->status=status;return s.state?s.state->status:status;}
Status valid(Storage&s,const Services&v,Word entry,Object o){
 const void*p[]={&s,s.state,s.index,&v,o.data};const std::size_t n[]={sizeof s,sizeof(*s.state),sizeof(*s.index),sizeof v,o.bytes};
 for(unsigned i=0;i<5;++i){if(!span(p[i],n[i]))return Status::InvalidStorage;for(unsigned j=0;j<i;++j)if(overlap(p[i],n[i],p[j],n[j]))return Status::InvalidStorage;}
 if(s.state->status!=Status::Ok)return s.state->status;if(s.state->busy)return fail(s,Status::Reentrant);
 switch(entry){case 0x15da3c:case 0x15da64:case 0x15ec5c:case 0x15de6c:case 0x15e1bc:case 0x15e2cc:case 0x15e3ec:case 0x15e030:case 0x15e110:break;default:return fail(s,Status::UnsupportedEntry);}
 if(o.bytes<0xec0||o.bytes>0x100000)return fail(s,Status::InvalidObject);if(s.state->context>1)return fail(s,Status::UnsupportedContext);
 if((entry==0x15e030||entry==0x15e110)&&read(o.data+0x4ec)>1)return fail(s,Status::InvalidObject);
 if(entry==0x15da64||entry==0x15de6c||entry==0x15e3ec){for(unsigned at:{0xe78u,0xe7cu}){const Word d=read(o.data+at);if(d>0x40000000u&&d<0x80000000u)return fail(s,Status::UnsupportedContext);}}
 if(s.index->id){for(unsigned at=2;ntgui_packets::metadata[at]!=255;at+=2+ntgui_packets::metadata[at+1]*3)if(read(s.index->bytes+ntgui_packets::metadata[at]*2,2)!=at)return fail(s,Status::InvalidIndex);}
 return Status::Ok;
}
bool ensure(Storage&s,const Services&v){
 if(s.index->id)return true;if(!v.allocate){fail(s,Status::InvalidService);return false;}Word id=0;const bool okay=v.allocate(v.user,208,id,s.index->bytes);if(!okay){fail(s,Status::ServiceFailure);return false;}s.index->id=id;if(s.state->status!=Status::Ok)return false;if(!id){fail(s,Status::AllocationFailure);return false;}
 for(unsigned at=2;ntgui_packets::metadata[at]!=255;at+=2+ntgui_packets::metadata[at+1]*3)write(s.index->bytes+ntgui_packets::metadata[at]*2,at,2);return true;
}
struct Field {Word key,value;};
bool ad(Storage&s,const Services&v,std::uint8_t*p,Word reg,const Field*fields=nullptr,unsigned count=0){
 if(!ensure(s,v))return false;const Word logical=reg&0x80?(reg&~0x80u)+s.state->context:reg;if(logical>=99){fail(s,Status::InvalidIndex);return false;}
 const Word at=read(s.index->bytes+logical*2,2);if(at>=sizeof(ntgui_packets::metadata)){fail(s,Status::InvalidIndex);return false;}std::uint64_t value=0;
 for(unsigned j=0;j<count;++j){const auto&f=fields[j];if(!f.key)break;bool found=false;for(Word i=0;i<ntgui_packets::metadata[at+1];++i){const Word pos=at+2+i*3;if(ntgui_packets::metadata[pos]==f.key){value|=std::uint64_t(f.value)<<(ntgui_packets::metadata[pos+1]&63);found=true;break;}}if(!found){value=0;break;}}
 write(p+8,reg,8);write(p,value,8);return true;
}
template<std::size_t N>bool emit(Storage&s,const Services&v,std::uint8_t*p,Word reg,const Field(&fields)[N]){return ad(s,v,p,reg,fields,unsigned(N));}
void tag(std::uint8_t*p,Word count){write(p,0x1000000000008000ull|count,8);write(p+8,14,8);}
void image_tag(std::uint8_t*p,Word count){write(p,0x0800000000008000ull|count,8);write(p+8,0,8);}
Word asr(Word x,unsigned bits){return Word(std::int32_t(x)>>bits);}
Word ceil64(Word x){Word v=x+63;if(v&0x80000000u)v=x+126;return asr(v,6);}
Word palette(Word w,Word h){const Word area=ceil64(w)*ceil64(h)*0x1000;Word rounded=area+255;if(rounded&0x80000000u)rounded=area+510;return asr(rounded,8)+0x3000;}
Word exponent(Word x){Word n=0;while(std::int32_t(Word(1)<<n)<std::int32_t(x))++n;return n;}
void format(Object o){const Word fmt=read(o.data+0xe84);write(o.data+0xe74,fmt==1?3:fmt==2?2:fmt==0x13?1:4);}
bool upload(Storage&s,const Services&v,Object o,bool pal){
 auto*p=o.data;const Word w=read(p+0xe78),h=read(p+0xe7c);const Word start=pal?0xa60:0x920;
 tag(p+start,5);if(!ad(s,v,p+start+16,0x3f))return false;
 const Field transfer[]={{0x6b,pal?palette(w,h):0x3000},{0x6c,pal?4:ceil64(w)},{0x6d,pal?0:read(p+0xe84)}};const Field size[]={{0xd3,pal?16:w},{0xd4,pal?16:h}};const Field position[]={{0xd1,0},{0xd2,0}};const Field direction[]={{0xce,0}};
 if(!emit(s,v,p+start+32,0x50,transfer)||!emit(s,v,p+start+48,0x52,size)||!emit(s,v,p+start+64,0x51,position)||!emit(s,v,p+start+80,0x53,direction))return false;
 Word bytes=w*h*read(p+0xe74);if(bytes&0x80000000u)bytes+=15;image_tag(p+start+96,pal?64:asr(bytes,4));return true;
}
bool draw(Storage&s,const Services&v,Object o){
 auto*p=o.data;const Word w=read(p+0xe78),h=read(p+0xe7c);tag(p+0xba0,20);if(!ad(s,v,p+0xbb0,0x3f))return false;
 const Field tex0[]={{0xb6,0x3000},{0xb7,ceil64(w)},{0x30,read(p+0xe84)},{0xb8,exponent(w)},{0xb9,exponent(h)},{0xba,1},{0xbb,0},{0xbc,palette(w,h)},{0xbd,0},{0xbe,0},{0xbf,0},{0xc0,1}};
 const Field tex1[]={{0xc1,1},{0xc2,0},{0xc3,1},{0xc4,1},{0xc5,0},{0xc6,0},{0xc7,16}};
 const Field test[]={{0xae,1},{0xaf,6},{0xb0,0},{0xb1,0},{0xb2,0},{0xb4,0},{0xb5,0}};
 const Field clamp[]={{0x6e,1},{0x6f,1},{0x70,0},{0x71,255},{0x72,0},{0x73,255}};
 const Field alpha[]={{0x63,0},{0x64,1},{0x65,0},{0x66,1},{0x67,128}};const Field fba[]={{0x9a,0}};
 const Field prim[]={{0x9b,4},{0x9c,1},{0x9d,1},{0x9e,0},{0x9f,1},{0xa0,0},{0xa1,1},{0xa2,s.state->context},{0x67,0}};
 if(!emit(s,v,p+0xbc0,0x86,tex0)||!emit(s,v,p+0xbd0,0x94,tex1)||!emit(s,v,p+0xbe0,0xc7,test)||!emit(s,v,p+0xbf0,0x88,clamp)||!emit(s,v,p+0xc00,0xc2,alpha)||!emit(s,v,p+0xc10,0x49,fba)||!emit(s,v,p+0xc20,0,prim))return false;
 for(unsigned i=0;i<4;++i)if(!ad(s,v,p+0xc30+i*48,1)||!ad(s,v,p+0xc40+i*48,3)||!ad(s,v,p+0xc50+i*48,5))return false;return true;
}
bool build(Storage&s,const Services&v,Object o){
 auto*p=o.data;if(!upload(s,v,o,false))return false;write(p+0x910,0x10000007);write(p+0x914,0);write(p+0x918,0);write(p+0x91c,0x50000007);write(p+0x9a0,0x60000000);std::memset(p+0x9a4,0,12);std::memcpy(p+0x9b0,p+0x910,0xa0);
 if(!upload(s,v,o,true))return false;write(p+0xa50,0x10000007);write(p+0xa54,0);write(p+0xa58,0);write(p+0xa5c,0x50000007);write(p+0xae0,0x60000000);std::memset(p+0xae4,0,12);std::memcpy(p+0xaf0,p+0xa50,0xa0);
 if(!draw(s,v,o))return false;write(p+0xb90,0x10000015);write(p+0xb94,0);write(p+0xb98,0);write(p+0xb9c,0x50000015);write(p+0xcf0,0x60000000);std::memset(p+0xcf4,0,12);std::memcpy(p+0xd00,p+0xb90,0x170);return true;
}
}
Status initialize(Storage&s,const Services&v,Word entry,Object o) noexcept {
 auto status=valid(s,v,entry,o);if(status!=Status::Ok)return status;s.state->busy=true;auto*p=o.data;
 if(entry==0x15da3c)write(p+0xe70,0);
 else if(entry==0x15ec5c)format(o);
 else if(entry==0x15da64){write(p+0x4d0,2);format(o);write(p+0xea8,2);write(p+0xeb0,~std::uint64_t(0),8);build(s,v,o);}
 else if(entry==0x15de6c)build(s,v,o);
 else if(entry==0x15e1bc||entry==0x15e2cc)upload(s,v,o,entry==0x15e2cc);
 else if(entry==0x15e3ec)draw(s,v,o);
 else {const bool pal=entry==0x15e110;const Word bank=read(p+0x4ec),address=read(p+(pal?0xe94:0xe90));const Word size=pal?64:(read(p+0xe78)*read(p+0xe7c)*read(p+0xe74))>>4;const Word at=(pal?0xad0:0x990)+bank*0xa0;write(p+at,0x30000000u|size);write(p+at+4,address&0x0fffffffu);write(p+at+8,0);write(p+at+12,0x50000000u|(size&0xffff));}
 s.state->busy=false;return s.state->status;
}
}
