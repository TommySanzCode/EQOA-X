#include "frame.hpp"
#include <cstring>
using namespace eqoa::ntgui_root_frame;
namespace {
struct Work {Word image[0x5000/4],methods[2],trace[224]{};Word used=0,mode=0,at=0;};
Word& word(Work&w,Id address){return w.image[(address-0x60000)/4];}
bool record(Work&w,Word entry,Word object,Word aux,Word count,const Word*args){
 if(w.used==32)return false;auto*row=w.trace+w.used++*7;row[0]=entry;row[1]=object;row[2]=aux;row[3]=count;for(unsigned i=0;i<count;++i)row[4+i]=args[i];
 if(w.used==w.at){switch(w.mode){case 1:word(w,0x600a4)^=1;word(w,0x60990)=1;word(w,0x60994)=2;break;case 2:w.methods[0]=0x700030;w.methods[1]=0x700040;word(w,0x605d4)=0xfffffff0;break;case 3:word(w,0x64528)=0x64000;word(w,0x640ac)=1;word(w,0x640b4)=0;word(w,0x640b0)=1;break;case 4:word(w,0x609b0)=0;word(w,0x604ec)^=1;break;case 5:word(w,0x605a0)=0x80000000;word(w,0x60998)=0x7fffffff;break;}}
 return true;
}
bool invoke(void*u,Word entry,Id object,const Word*args,std::size_t count){return count<=3&&record(*static_cast<Work*>(u),entry,object,0,Word(count),args);}
bool callbacks(void*u,Id head,Id object,const Word(&payload)[3]){return record(*static_cast<Work*>(u),0x151524,head,object,3,payload);}
}
extern "C" unsigned root_frame_run(const std::uint8_t*in,std::uint8_t*out){
 Word header[3];std::memcpy(header,in,12);Work w{};w.mode=header[1];w.at=header[2];std::memcpy(w.methods,in+12,8);std::memcpy(w.image,in+20,sizeof w.image);
 const Region regions[]={{0x60000,reinterpret_cast<std::uint8_t*>(w.image),sizeof w.image},{0x1c2d7c,reinterpret_cast<std::uint8_t*>(w.methods),8}};const World world{regions,2};const Services api{&w,invoke,callbacks};State state;
 const auto status=run(state,world,api,header[0],0x60000);const Word result[]={Word(status),state.failed_at,w.used,state.completed_services};std::memcpy(out,result,16);std::memcpy(out+16,w.methods,8);std::memcpy(out+24,w.trace,sizeof w.trace);std::memcpy(out+920,w.image,sizeof w.image);return Word(status);
}
