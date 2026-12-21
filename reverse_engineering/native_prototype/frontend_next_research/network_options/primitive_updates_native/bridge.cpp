#include "update.hpp"
#include <cstring>
using namespace eqoa::ntgui_primitive_updates;
namespace {
constexpr Word size=0xa30,capacity=32;
struct Work {alignas(8)std::uint8_t image[size];Word core=0,primitive=0,trace[capacity*7]{},used=0,mode=0,at=0;};
Word get(Work&w,Word o){Word v;std::memcpy(&v,w.image+o,4);return v;}void put(Work&w,Word o,Word v){std::memcpy(w.image+o,&v,4);}
bool method(void*u,Id klass,Word slot,Word&entry){auto&w=*static_cast<Work*>(u);if(slot!=0x80)return false;if(klass==0x1c28b0)entry=w.core;else if(klass==0x1c4208)entry=w.primitive;else return false;return true;}
bool invoke(void*u,Engine&,Word entry,Id object,const Value*args,std::size_t n){
 auto&w=*static_cast<Work*>(u);if(n>2||w.used==capacity)return false;Word*r=w.trace+w.used++*7;r[0]=entry;r[1]=object;r[2]=Word(n);for(std::size_t i=0;i<n;++i){r[3+i*2]=Word(args[i]);r[4+i*2]=Word(args[i]>>32);}
 if(w.used==w.at){switch(w.mode){
 case 1:put(w,0x4ec,get(w,0x4ec)^1);put(w,0x8b0,0x7f123456);break;
 case 2:put(w,0x5a0,0x80000001);put(w,0x5a4,0xffffffff);put(w,0x5d4,0xfedcba98);put(w,0x5ac,0x87654321);put(w,0x5b0,0x76543210);break;
 case 3:put(w,0x914,0x63000);put(w,0x910,0x64000);put(w,0x5a0,0x12345678);put(w,0x5a4,0x87654321);break;
 case 4:put(w,0x618,0x87654321);put(w,0x8b0,0xffeeddcc);put(w,0x8d4,0x80000000);break;
 case 5:w.core=0x700100;w.primitive=0x700200;put(w,0x5ac,0xffffffff);put(w,0x5b0,0x80000000);break;
 }}return true;
}
}
extern "C" unsigned primitive_update_run(const std::uint8_t*input,std::uint8_t*output){
 Word h[5];std::memcpy(h,input,sizeof h);Work w{};w.mode=h[1];w.at=h[2];w.core=h[3];w.primitive=h[4];std::memcpy(w.image,input+20,size);State state;const Services api{&w,method,invoke};const auto status=run(state,api,h[0],{0x60000,w.image,size});
 const Word out[]={Word(status),state.failed_at,w.used,state.completed_services,w.core,w.primitive};std::memcpy(output,out,sizeof out);std::memcpy(output+24,w.image,size);std::memcpy(output+24+size,w.trace,sizeof w.trace);return Word(status);
}
