#include "draw.hpp"
#include <cstring>
using namespace eqoa::ntgui_button_draw;
namespace {
constexpr Word size=0xa30,capacity=8,rowWords=25;
struct Work {alignas(8)std::uint8_t image[size];Word parent=0,trace[capacity*rowWords]{},used=0,mode=0,at=0;};
void put(Work&w,Word o,Word v){std::memcpy(w.image+o,&v,4);}
void changed(Work&w){if(w.used!=w.at)return;switch(w.mode){
 case 1:put(w,0x91c,0);put(w,0x920,0);std::memset(w.image+0x928,0x5a,32);break;
 case 2:put(w,0x910,0x64000);put(w,0x914,0x63000);break;
 case 3:w.parent=0x700200;put(w,0x914,0x65000);break;
 case 4:std::memset(w.image+0x950,0xe5,0x80);put(w,0x91c,0xffffffff);break;
 }}
Word*record(Work&w,Word entry,Id object,Word n){if(w.used==capacity)return nullptr;auto*r=w.trace+w.used++*rowWords;r[0]=entry;r[1]=object;r[2]=n;return r;}
bool method(void*u,Id klass,Word slot,Word&entry){auto&w=*static_cast<Work*>(u);if(klass!=0x1c4208||slot!=0x78)return false;entry=w.parent;return true;}
bool props(void*u,Id object,const Property*p,std::size_t n){auto&w=*static_cast<Work*>(u);auto*r=record(w,0x14c93c,object,Word(n));if(!r||n>3)return false;unsigned k=3;for(std::size_t i=0;i<n;++i){r[k++]=p[i].key;if(p[i].color){if(p[i].bytes!=16)return false;std::memcpy(r+k,p[i].color,16);k+=4;}else{r[k++]=Word(p[i].value);r[k++]=Word(p[i].value>>32);}}changed(w);return true;}
bool invoke(void*u,Word entry,Id object){auto&w=*static_cast<Work*>(u);if(!record(w,entry,object,0))return false;changed(w);return true;}
}
extern "C" unsigned button_draw_run(const std::uint8_t*input,std::uint8_t*output){
 Word h[3];std::memcpy(h,input,sizeof h);Work w{};w.mode=h[0];w.at=h[1];w.parent=h[2];std::memcpy(w.image,input+12,size);State state;Scratch scratch;const Services api{&w,method,props,invoke};const auto status=run(state,scratch,api,{0x60000,w.image,size});
 const Word out[]={Word(status),state.failed_at,w.used,state.completed_services,w.parent};std::memcpy(output,out,sizeof out);std::memcpy(output+20,w.image,size);std::memcpy(output+20+size,w.trace,sizeof w.trace);return Word(status);
}
