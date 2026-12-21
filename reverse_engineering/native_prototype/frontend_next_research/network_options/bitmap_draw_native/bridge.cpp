#include "draw.hpp"
#include <cstring>
namespace b=eqoa::ntgui_bitmap_draw;
namespace {
struct Work{b::State state;b::Services api;b::Object object;std::uint8_t image[0xec0]{};b::Word parent=0,mode=0,at=0,reject_at=0,calls=0,trace[32]{};};
template<class T>void put(Work&w,b::Word off,T v){std::memcpy(w.image+off,&v,sizeof v);}
b::Word get(Work&w,b::Word off){b::Word v;std::memcpy(&v,w.image+off,4);return v;}
bool method(void*u,b::Id klass,b::Word slot,b::Word&entry){if(klass!=0x1c4208||slot!=0x78)return false;entry=static_cast<Work*>(u)->parent;return true;}
bool invoke(void*u,b::Word entry,b::Id object){auto&w=*static_cast<Work*>(u);if(w.calls>=8)return false;auto*t=w.trace+w.calls*4;t[0]=entry;t[1]=object;t[2]=get(w,0xea8);t[3]=get(w,0xeb0);++w.calls;
 if(w.calls==w.at){
  if(w.mode==1){put<b::Word>(w,0xea8,0);put<std::uint64_t>(w,0xeb0,0);}
  if(w.mode==2)put<std::uint64_t>(w,0xeb0,1);
  if(w.mode==3){put<b::Word>(w,0x4ec,get(w,0x4ec)^1);put<b::Word>(w,0xe84,0x13);}
  if(w.mode==4){w.parent=0x700200;put<b::Word>(w,0x4ec,1);}
  if(w.mode==5){put<std::uint64_t>(w,0xeb0,0xffff000000000001ull);put<b::Word>(w,0xea8,1);}
  if(w.mode==6)b::run(w.state,w.api,w.object);
 }
 return w.calls!=w.reject_at;
}
}
extern "C" unsigned bitmap_draw_run(const std::uint8_t*input,std::uint8_t*output){Work w;b::Word f[4];std::memcpy(f,input,16);w.mode=f[0];w.at=f[1];w.parent=f[2];w.reject_at=f[3];std::memcpy(w.image,input+16,sizeof w.image);w.object={0x60000,w.image,sizeof w.image};w.api={&w,method,invoke};const auto result=b::run(w.state,w.api,w.object);const b::Word header[]={b::Word(result),w.state.failed_at,w.state.completed_services,w.calls,w.parent};std::memcpy(output,header,20);std::memcpy(output+20,w.image,sizeof w.image);std::memcpy(output+20+sizeof w.image,w.trace,sizeof w.trace);return b::Word(result);}
