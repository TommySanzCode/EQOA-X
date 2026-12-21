#include "draw.hpp"
#include <cstring>
using namespace eqoa::ntgui_widget_draw;
namespace {
constexpr Word base=0x60000,words=0x6000/4,capacity=64,stride=13;
struct Work {Word image[words],globals[11],klass[84],trace[capacity*stride]{};Word used=0,mode=0,at=0;};
Word&word(Work&w,Word a){return w.image[(a-base)/4];}
bool observe(Work&w,Word entry,Id object,const Value*args,std::size_t count){
 if(w.used==capacity||count>5)return false;Word*row=w.trace+w.used++*stride;row[0]=entry;row[1]=object;row[2]=Word(count);
 for(std::size_t i=0;i<count;++i){row[3+i*2]=Word(args[i]);row[4+i*2]=Word(args[i]>>32);}
 if(w.used==w.at){switch(w.mode){
 case 1:word(w,base+0x4ec)^=1;word(w,base+0x9c)=0x89abcdef;break;
 case 2:word(w,base+0x570)=0;word(w,base+0x574)=0;word(w,base+0x620)=0;break;
 case 3:word(w,base+0x5b4)=1;word(w,base+0x5e8)=0x700030;break;
 case 4:word(w,base+0x858)=0;word(w,base+0x85c)=0x12345678;word(w,base+0x860)=0xfedcba98;break;
 case 5:word(w,base+0x868)^=1;w.klass[0x78/4]=0x14d5bc;break;
 case 6:word(w,base+0x5a0)=0x80000001;word(w,base+0x5a4)=0xffffffff;word(w,base+0x5e4)=0x87654321;word(w,base+0x5e0)=0xfedcba98;break;
 }}return true;
}
bool invoke(void*u,Engine&,Word e,Id o,const Value*a,std::size_t n){return observe(*static_cast<Work*>(u),e,o,a,n);}
bool callback(void*u,Engine&,Id h,Id o,Word p){const Value args[]={h,p};return observe(*static_cast<Work*>(u),0x151524,o,args,2);}
}
extern "C" unsigned draw_run(const Word*in,Word*out){
 Work w{};w.mode=in[2];w.at=in[3];std::memcpy(w.image,in+4,sizeof w.image);std::memcpy(w.globals,in+4+words,sizeof w.globals);std::memcpy(w.klass,in+15+words,sizeof w.klass);
 Region regions[]={{base,reinterpret_cast<std::uint8_t*>(w.image),sizeof w.image},{0x502f00,reinterpret_cast<std::uint8_t*>(w.globals),sizeof w.globals},{0x1c28b0,reinterpret_cast<std::uint8_t*>(w.klass),sizeof w.klass}};
 const World world{regions,3};const Services api{&w,invoke,callback};State state;const auto status=run(state,world,api,in[0],in[1]);
 out[0]=Word(status);out[1]=state.failed_at;out[2]=w.used;out[3]=state.completed_services;
 std::memcpy(out+4,w.image,sizeof w.image);std::memcpy(out+4+words,w.globals,sizeof w.globals);std::memcpy(out+15+words,w.klass,sizeof w.klass);std::memcpy(out+99+words,w.trace,sizeof w.trace);return Word(status);
}
