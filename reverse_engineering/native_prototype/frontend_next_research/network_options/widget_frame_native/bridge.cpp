#include "frame.hpp"
#include <cstring>
using namespace eqoa::ntgui_widget_frame;
namespace {
constexpr Word base=0x60000,words=0x6000/4;constexpr unsigned capacity=256;
struct Work {Word image[words],globals[3],trace[capacity*5]{};Word used=0,mode=0,at=0;};
Word& word(Work&w,Word a){return w.image[(a-base)/4];}
bool callback(void*u,Engine&e,Word entry,Id object,const Value*args,std::size_t n){
 auto&w=*static_cast<Work*>(u);if(w.used==capacity||n>1)return false;Word*row=w.trace+w.used++*5;row[0]=entry;row[1]=object;row[2]=Word(n);row[3]=n?Word(args[0]):0;row[4]=n?Word(args[0]>>32):0;
 if(w.used==w.at){switch(w.mode){
 case 1:word(w,base+0x4c)=0x64600;word(w,base+0x98)=1;break;
 case 2:word(w,0x65010)=0x63000;word(w,0x65008)=base+0x840;break;
 case 3:w.globals[1]^=1;word(w,base+0x4ec)^=1;word(w,base+0x854)=0;break;
 case 4:word(w,base+0x4c)=0x64600;word(w,base+0xac)=1;break;
 case 5:word(w,0x65008)=0x65020;word(w,0x61000+0xa4)=0;word(w,0x62000+0xa4)=1;break;
 }}
 if(entry==0x700100)return e.execute(0x150054,object);
 return true;
}
}
extern "C" unsigned frame_run(const Word*in,Word*out){
 Work w{};w.mode=in[4];w.at=in[5];std::memcpy(w.image,in+6,sizeof w.image);std::memcpy(w.globals,in+6+words,sizeof w.globals);
 Region regions[]={{base,reinterpret_cast<std::uint8_t*>(w.image),sizeof w.image},{0x502ee8,reinterpret_cast<std::uint8_t*>(w.globals),4},{0x502f28,reinterpret_cast<std::uint8_t*>(w.globals+1),4},{0x10c7508,reinterpret_cast<std::uint8_t*>(w.globals+2),4}};
 const World world{regions,4};const Services services{&w,callback};State state;
 const auto status=run(state,world,services,in[0],in[1],Value(in[2])|Value(in[3])<<32);
 out[0]=Word(status);out[1]=state.failed_at;out[2]=w.used;out[3]=state.completed_services;std::memcpy(out+4,w.image,sizeof w.image);std::memcpy(out+4+words,w.globals,sizeof w.globals);std::memcpy(out+7+words,w.trace,sizeof w.trace);return Word(status);
}
