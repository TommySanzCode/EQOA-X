#include "frame.hpp"
#include <cstring>
using namespace eqoa::ntgui_pane_frame;
namespace {
constexpr Word size=0x5f00,capacity=16;
struct Work {alignas(8)std::uint8_t image[size];Word parent=0,update=0,trace[capacity*2]{},used=0,mode=0,at=0;};
Word get(Work&w,Word at){Word v;std::memcpy(&v,w.image+at,4);return v;}void put(Work&w,Word at,Word v){std::memcpy(w.image+at,&v,4);}
bool method(void*u,Id klass,Word slot,Word&entry){auto&w=*static_cast<Work*>(u);if(klass!=0x1c4208||(slot!=0x78&&slot!=0x80))return false;entry=slot==0x78?w.parent:w.update;return true;}
bool invoke(void*u,Engine&,Word entry,Id object){
 auto&w=*static_cast<Work*>(u);if(w.used==capacity)return false;auto*r=w.trace+w.used++*2;r[0]=entry;r[1]=object;
 if(w.used==w.at){switch(w.mode){case 1:put(w,0x4ec,get(w,0x4ec)^1u);break;case 2:{const Word offsets[]={0x5ef8,0x5ee8,0x5eec,0x5ef0,0x5ef4,0x5ed4,0x5ed8,0x5edc,0x5ee0};for(auto off:offsets)put(w,off,get(w,off)^0xffffffffu);break;}case 3:w.parent=0x700100;w.update=0x700200;put(w,0x5dc,0xffffffff);put(w,0x5ee4,0x80000000);break;case 4:put(w,0x5dc,0x80000000);put(w,0x5ee4,0x7fffffff);break;}}
 return true;
}
}
extern "C" unsigned pane_frame_run(const std::uint8_t*input,std::uint8_t*output){
 Word h[5];std::memcpy(h,input,sizeof h);Work w{};w.mode=h[1];w.at=h[2];w.parent=h[3];w.update=h[4];std::memcpy(w.image,input+20,size);State state;const Services api{&w,method,invoke};const auto status=run(state,api,h[0],{0x60000,w.image,size});
 const Word out[]={Word(status),state.failed_at,w.used,state.completed_services,w.parent,w.update};std::memcpy(output,out,sizeof out);std::memcpy(output+24,w.image,size);std::memcpy(output+24+size,w.trace,sizeof w.trace);return Word(status);
}
