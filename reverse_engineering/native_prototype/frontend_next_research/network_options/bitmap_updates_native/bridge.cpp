#include "update.hpp"
#include <cstring>
namespace b=eqoa::ntgui_bitmap_updates;
namespace {
struct Work{b::State state;b::Services api;b::Object object;std::uint8_t image[0xec0]{};b::Word mode=0,parent=0,calls=0,trace[4]{};bool reject=false;};
template<class T>void put(Work&w,b::Word off,T value){std::memcpy(w.image+off,&value,sizeof value);}
b::Word get(Work&w,b::Word off){b::Word value;std::memcpy(&value,w.image+off,4);return value;}
bool method(void*u,b::Id klass,b::Word slot,b::Word&entry){if(klass!=0x1c4208||slot!=0x80)return false;entry=static_cast<Work*>(u)->parent;return true;}
bool invoke(void*u,b::Word entry,b::Id object){auto&w=*static_cast<Work*>(u);if(w.calls)return false;++w.calls;w.trace[0]=entry;w.trace[1]=object;w.trace[2]=get(w,0x4ec);w.trace[3]=get(w,0x5a0);
 if(w.mode==1)put<b::Word>(w,0x4ec,get(w,0x4ec)^1);
 if(w.mode==2){put<b::Word>(w,0x5a0,0xfffff123);put<b::Word>(w,0x5b0,777);put<b::Word>(w,0x5ac,313);put<b::Word>(w,0xea4,2);put<b::Word>(w,0xe80,1000);}
 if(w.mode==3){std::memset(w.image+0x5c0,231,16);put<b::Word>(w,0x618,0xffffffff);}
 if(w.mode==4){put<b::Word>(w,0xe88,1);put<b::Word>(w,0xe8c,0xffffffff);put<b::Word>(w,0xe9c,0xffffffff);}
 if(w.mode==5)b::run(w.state,w.api,0x15dbbc,w.object);
 return !w.reject;
}
}
extern "C" unsigned bitmap_updates_run(const std::uint8_t*input,std::uint8_t*output){Work w;b::Word fields[3];std::memcpy(fields,input,12);const auto entry=fields[0];w.mode=fields[1];w.parent=fields[2];std::memcpy(w.image,input+12,sizeof w.image);w.object={0x60000,w.image,sizeof w.image};w.api={&w,method,invoke};const auto result=b::run(w.state,w.api,entry,w.object);const b::Word header[]={b::Word(result),w.state.failed_at,w.state.completed_services,w.state.color_writes,w.state.coordinate_writes,w.state.uv_writes,b::Word(w.state.busy),w.calls};std::memcpy(output,header,32);std::memcpy(output+32,w.image,sizeof w.image);std::memcpy(output+32+sizeof w.image,w.trace,sizeof w.trace);return b::Word(result);}
