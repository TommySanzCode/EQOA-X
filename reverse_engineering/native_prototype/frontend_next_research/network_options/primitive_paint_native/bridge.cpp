#include "paint.hpp"
#include <cstring>
namespace p=eqoa::ntgui_primitive_paint;
namespace {
struct Work{p::State state;p::Services api;p::Object object;std::uint8_t image[0x908]{};p::Word parent=0,mode=0,at=0,fail_at=0,count=0,trace[12]{};};
template<class T>void put(Work&w,p::Word at,T v){std::memcpy(w.image+at,&v,sizeof v);}
bool method(void*u,p::Id klass,p::Word slot,p::Word&out){if(klass!=0x1c28b0||slot!=0x74)return false;out=static_cast<Work*>(u)->parent;return true;}
bool invoke(void*u,p::Word entry,p::Id object){auto&w=*static_cast<Work*>(u);if(w.count>=3)return false;w.trace[w.count*4]=entry;w.trace[w.count*4+1]=object;p::Word active;std::memcpy(&active,w.image+0x8a0,4);w.trace[w.count*4+2]=active;p::Word current;std::memcpy(&current,w.image+0x880,4);w.trace[w.count*4+3]=current;++w.count;
 if(w.count==w.at){
  if(w.mode==1){put<p::Word>(w,0x5f8,0);put<p::Word>(w,0x9c,0);put<p::Word>(w,0x8a0,0);}
  if(w.mode==2){put<p::Word>(w,0x5f8,1);put<p::Word>(w,0x9c,1);put<p::Word>(w,0x4ec,1);}
  if(w.mode==3){put<p::Word>(w,0x8a0,1);put<std::int64_t>(w,0x880,7);put<std::int64_t>(w,0x888,7);put<std::int64_t>(w,0x890,3);put<std::int64_t>(w,0x898,65536);}
  if(w.mode==4){put<p::Word>(w,0x8a0,1);put<std::int64_t>(w,0x898,32768);std::memset(w.image+0x8c0,17,4);std::memset(w.image+0x8d0,231,4);}
  if(w.mode==5)p::run(w.state,w.api,w.object);
 }
 return w.count!=w.fail_at;
}
}
extern "C" unsigned primitive_paint_run(const std::uint8_t*input,std::uint8_t*output){Work w;p::Word f[4];std::memcpy(f,input,16);w.mode=f[0];w.at=f[1];w.parent=f[2];w.fail_at=f[3];std::memcpy(w.image,input+16,sizeof w.image);w.object={0x60000,w.image,sizeof w.image};w.api={&w,method,invoke};const auto result=p::run(w.state,w.api,w.object);const p::Word header[]={p::Word(result),w.state.failed_at,w.state.completed_services,w.count};std::memcpy(output,header,16);std::memcpy(output+16,w.image,sizeof w.image);std::memcpy(output+16+sizeof w.image,w.trace,sizeof w.trace);return p::Word(result);}
