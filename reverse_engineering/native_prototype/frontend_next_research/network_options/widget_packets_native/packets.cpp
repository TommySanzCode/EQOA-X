#include "packets.hpp"
#include "metadata.hpp"
namespace eqoa::ntgui_packets { namespace {
bool span(const void*p,std::size_t n)noexcept{return !n||(p&&std::uintptr_t(p)<=~std::uintptr_t(0)-(n-1));}
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn)noexcept{if(!an||!bn)return false;auto x=std::uintptr_t(a),y=std::uintptr_t(b);return x<=y?y-x<an:x-y<bn;}
Word read(const std::uint8_t*p,unsigned n=4)noexcept{Word x=0;for(unsigned i=0;i<n;++i)x|=Word(p[i])<<(i*8);return x;}
void write(std::uint8_t*p,std::uint64_t value,unsigned n=4)noexcept{for(unsigned i=0;i<n;++i)p[i]=std::uint8_t(value>>(i*8));}
Status fail(Storage&s,Status e)noexcept{if(s.state&&s.state->status==Status::Ok)s.state->status=e;return s.state?s.state->status:e;}
Status valid(Storage&s,const Services&v,Object o,Word entry)noexcept{
 if(!s.state||!s.index)return Status::InvalidStorage;
 const void*p[]={&s,s.state,s.index,&v,o.data};std::size_t n[]={sizeof s,sizeof(State),sizeof(Index),sizeof v,o.bytes};
 //Storage overlap is rejected out of band: writing a sticky status through an
 //aliased State could itself corrupt the object/index we must preserve.
 for(unsigned i=0;i<5;++i){if(!span(p[i],n[i]))return Status::InvalidStorage;for(unsigned j=i+1;j<5;++j)if(overlap(p[i],n[i],p[j],n[j]))return Status::InvalidStorage;}
 if(s.state->status!=Status::Ok)return s.state->status;
 if(s.state->busy)return fail(s,Status::Reentrant);
 if(entry!=0x14d998&&entry!=0x1566dc&&entry!=0x156478)return fail(s,Status::UnsupportedEntry);
 if(!o.data||o.bytes<(entry==0x14d998?0x620U:0x908U)||o.bytes>0x100000U)return fail(s,Status::InvalidObject);
 if(s.state->context>1)return fail(s,Status::UnsupportedContext);
 if(entry!=0x14d998&&read(o.data+0x4ec)>1)return fail(s,Status::InvalidObject);
 if(s.index->id){for(unsigned at=2;metadata[at]!=255;at+=2+metadata[at+1]*3)if(read(s.index->bytes+metadata[at]*2,2)!=at)return fail(s,Status::InvalidIndex);}
 return Status::Ok;
}
bool ensure(Storage&s,const Services&v)noexcept{
 if(s.index->id)return true;
 if(!v.allocate){fail(s,Status::InvalidService);return false;}
 Id id=0;bool ok=v.allocate(v.user,208,id,s.index->bytes);
 if(!ok){fail(s,Status::ServiceFailure);return false;}
 s.index->id=id; //Original global store occurs before the null assertion.
 if(s.state->status!=Status::Ok)return false;
 if(!id){fail(s,Status::AllocationFailure);return false;}
 for(unsigned at=2;metadata[at]!=255;at+=2+metadata[at+1]*3)write(s.index->bytes+metadata[at]*2,at,2);
 return true;
}
struct Field {Word key,value;};
constexpr Field test[]={{0xae,1},{0xaf,6},{0xb0,0},{0xb1,0},{0xb2,0},{0xb4,0},{0xb5,0}};
constexpr Field clamp[]={{0x6e,0},{0x6f,0},{0x70,0},{0x71,255},{0x72,0},{0x73,255}};
constexpr Field alpha[]={{0x63,0},{0x64,1},{0x65,0},{0x66,1},{0x67,128}};
constexpr Field fba[]={{0x9a,0}};
bool ad(Storage&s,const Services&v,std::uint8_t*p,Word reg,const Field*fields=nullptr,unsigned count=0)noexcept{
 if(!ensure(s,v))return false;
 const Word logical=(reg&0x80)?(reg&~0x80U)+s.state->context:reg;
 if(logical>=99){fail(s,Status::InvalidIndex);return false;}
 Word at=read(s.index->bytes+logical*2,2);if(at>=sizeof metadata){fail(s,Status::InvalidIndex);return false;}
 std::uint64_t value=0;
 for(unsigned j=0;j<count;++j){const auto&f=fields[j];if(!f.key)break;bool found=false;for(Word i=0;i<metadata[at+1];++i){Word pos=at+2+i*3;if(metadata[pos]==f.key){value|=std::uint64_t(f.value)<<(metadata[pos+1]&63);found=true;break;}}if(!found){value=0;break;}}
 //1702cc stores the raw flagged register ID, not its lookup normalization.
 write(p+8,reg,8);write(p,value,8);return true;
}
template<std::size_t N>bool emit(Storage&s,const Services&v,std::uint8_t*p,Word reg,const Field(&f)[N])noexcept{return ad(s,v,p,reg,f,unsigned(N));}
void tag(std::uint8_t*p,Word count)noexcept{write(p,0x8000U|count);write(p+4,0x10000000);write(p+8,14,8);}
bool core_front(Storage&s,const Services&v,std::uint8_t*p)noexcept{
 const Field front_prim[]={{0x9b,4},{0x9c,0},{0x9d,0},{0x9e,0},{0x9f,read(p+0x5dc)},{0xa0,0},{0xa1,1},{0xa2,s.state->context},{0x67,1}};
 tag(p+0xe0,16);
 if(!emit(s,v,p+0xf0,0xc7,test)||!emit(s,v,p+0x100,0x88,clamp)||!emit(s,v,p+0x110,0xc2,alpha)||!emit(s,v,p+0x120,0x49,fba)||!emit(s,v,p+0x130,0,front_prim)||!ad(s,v,p+0x140,1))return false;
 for(unsigned i=0;i<10;++i)if(!ad(s,v,p+0x150+i*16,5))return false;
 return true;
}
bool core_back(Storage&s,const Services&v,std::uint8_t*p)noexcept{
 const Field back_prim[]={{0x9b,4},{0x9c,1},{0x9d,0},{0x9e,0},{0x9f,read(p+0x5dc)},{0xa0,0},{0xa1,1},{0xa2,s.state->context},{0x67,0}};
 tag(p+0x1f0,12);
 if(!emit(s,v,p+0x200,0xc7,test)||!emit(s,v,p+0x210,0xc2,alpha)||!emit(s,v,p+0x220,0x49,fba)||!emit(s,v,p+0x230,0,back_prim))return false;
 for(unsigned i=0;i<8;++i)if(!ad(s,v,p+0x240+i*16,(i&1)?5:1))return false;
 return true;
}
void header(std::uint8_t*p,Word count)noexcept{write(p,0x10000000U|count);write(p+4,0);write(p+8,0);write(p+12,0x50000000U|count);}
void end_tag(std::uint8_t*p)noexcept{write(p,0x60000000);write(p+4,0);write(p+8,0);write(p+12,0);}
void copy(std::uint8_t*to,const std::uint8_t*from,unsigned bytes)noexcept{for(unsigned i=0;i<bytes;++i)to[i]=from[i];}
bool core(Storage&s,const Services&v,std::uint8_t*p)noexcept{write(p+0x4ec,0);if(!core_front(s,v,p)||!core_back(s,v,p))return false;header(p+0xd0,30);end_tag(p+0x2c0);copy(p+0x2d0,p+0xd0,0x200);return true;}
bool primitive(Storage&s,const Services&v,std::uint8_t*p)noexcept{
 const Field primitive_prim[]={{0x9b,4},{0x9c,0},{0x9d,0},{0x9e,0},{0x9f,1},{0xa0,0},{0xa1,1},{0xa2,s.state->context},{0x67,0}};
 auto*q=p+0x620+read(p+0x4ec)*0x130;tag(q+0x10,16);
 const Field color[]={{0xa4,p[0x8d0]},{0xa5,p[0x8d1]},{100,p[0x8d2]},{99,p[0x8d3]}};
 if(!emit(s,v,q+0x20,0xc7,test)||!emit(s,v,q+0x30,0x88,clamp)||!emit(s,v,q+0x40,0xc2,alpha)||!emit(s,v,q+0x50,0x49,fba)||!emit(s,v,q+0x60,0,primitive_prim)||!emit(s,v,q+0x70,1,color))return false;
 for(unsigned i=0;i<10;++i)if(!ad(s,v,q+0x80+i*16,5))return false;
 header(p+0x620,17);end_tag(p+0x740);copy(p+0x750,p+0x620,0x130);return true;
}
}
Status initialize(Storage&s,const Services&v,Word entry,Object o)noexcept{
 const auto validation=valid(s,v,o,entry);if(validation!=Status::Ok)return validation;
 if(s.state->busy)return fail(s,Status::Reentrant);
 s.state->busy=true;
 if(entry==0x14d998)core(s,v,o.data);
 else if(primitive(s,v,o.data)&&entry==0x156478){write(o.data+0x888,1000,8);write(o.data+0x890,8,8);write(o.data+0x898,0,8);write(o.data+0x880,0,8);write(o.data+0x898,0,8);write(o.data+0x880,0,8);Word delta=read(o.data+0x904);write(o.data+0x890,std::uint64_t(delta)|((delta&0x80000000U)?0xffffffff00000000ULL:0),8);write(o.data+0x8a0,0);write(o.data+0x8c0,read(o.data+0x8d0));o.data[0x8c3]=0;write(o.data+0x8b0,read(o.data+0x8c0));}
 s.state->busy=false;return s.state->status;
}
}
