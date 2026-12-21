#include "paint.hpp"
#include <cstring>
namespace p=eqoa::ntgui_label_paint;
namespace {
struct Work {p::State state;p::Scratch scratch;p::Services api;p::Object object;std::uint8_t image[2528]{};p::Word parent=0,mode=0,at=0,fail_at=0,count=0,trace[24]{};};
p::Word get(Work&w,p::Word at){p::Word v;std::memcpy(&v,w.image+at,4);return v;}
void put(Work&w,p::Word at,p::Word v){std::memcpy(w.image+at,&v,4);}
void mutate(Work&w){
 if(w.count!=w.at)return;
 if(w.mode==1){std::memset(w.image+0x9c0,0xe5,16);put(w,0x618,0xffffffff);w.parent=0x700200;}
 if(w.mode==2)put(w,0x9d0,get(w,0x9d0)?0:1);
 if(w.mode==3){put(w,0x924,0xdeadbeef);put(w,0x928,0);}
 if(w.mode==4)put(w,0x9d0,0x80000000);
 if(w.mode==5)p::run(w.state,w.scratch,w.api,0x154590,w.object);
}
bool event(Work&w,p::Word entry,p::Word object,const std::uint8_t*colors=nullptr){
 if(w.count>=4)return false;auto*t=w.trace+w.count*6;t[0]=entry;t[1]=object;if(colors)std::memcpy(t+2,colors,16);++w.count;mutate(w);return w.count!=w.fail_at;
}
bool color(void*u,const std::uint8_t*data,std::size_t n){auto&w=*static_cast<Work*>(u);return n==16&&event(w,0x1529ac,0,data);}
bool method(void*u,p::Id klass,p::Word slot,p::Word&out){if(klass!=0x1c4208||(slot!=0x74&&slot!=0x78))return false;out=static_cast<Work*>(u)->parent;return true;}
bool invoke(void*u,p::Word entry,p::Id object){return event(*static_cast<Work*>(u),entry,object);}
}
extern "C" unsigned label_paint_run(const std::uint8_t*input,std::uint8_t*output){
 Work w; p::Word fields[5];std::memcpy(fields,input,20);const auto entry=fields[0];w.mode=fields[1];w.at=fields[2];w.parent=fields[3];w.fail_at=fields[4];std::memcpy(w.image,input+20,2528);w.object={0x60000,w.image,sizeof w.image};w.api={&w,color,method,invoke};
 const auto status=p::run(w.state,w.scratch,w.api,entry,w.object);const p::Word header[]={p::Word(status),w.state.failed_at,w.state.completed_services,w.count,w.parent};std::memcpy(output,header,20);std::memcpy(output+20,w.image,2528);std::memcpy(output+2548,w.trace,96);return p::Word(status);
}
