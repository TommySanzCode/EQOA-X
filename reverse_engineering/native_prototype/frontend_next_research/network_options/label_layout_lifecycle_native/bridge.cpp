#include "layout.hpp"
#include <cstring>
namespace l=eqoa::ntgui_label_layout;namespace d=eqoa::ntgui_text_draw;
namespace {
struct Host {unsigned* out;unsigned events=0;bool mutate;};
unsigned get(l::Object o,unsigned off){unsigned w;std::memcpy(&w,o.data+off,4);return w;}
void put(l::Object o,unsigned off,unsigned w){std::memcpy(o.data+off,&w,4);}
bool base(void*p,l::Object o){auto&h=*static_cast<Host*>(p);auto*r=h.out+4*h.events++;r[0]=1;r[1]=get(o,0x98);r[2]=get(o,0x930);r[3]=0;put(o,0x98,0);if(h.mutate){put(o,0x5a0,get(o,0x5a0)-7);put(o,0x5ac,get(o,0x5ac)+24);}return true;}
bool resize(void*p,l::Object o,std::int32_t w,std::int32_t height){auto&h=*static_cast<Host*>(p);auto*r=h.out+4*h.events++;r[0]=2;r[1]=unsigned(w);r[2]=unsigned(height);r[3]=get(o,0x918);put(o,0x5ac,unsigned(w));put(o,0x5b0,unsigned(height));return true;}
}
extern "C" unsigned label_layout_run(unsigned entry,unsigned char*object,const unsigned char*font,std::size_t font_bytes,const unsigned char*body,std::size_t body_bytes,unsigned*cache_words,unsigned*result,unsigned*events,unsigned mutate){
 d::State cache;std::memcpy(static_cast<void*>(&cache),cache_words,sizeof cache);l::State state;l::Result r{result[0],result[1]};Host h{events,0,mutate!=0};l::Services svc{&h,base,resize};
 auto status=l::run(state,svc,entry,{0x2550000,object,2528},{font,font_bytes},{0x2530000,{body,body_bytes}},cache,r);
 std::memcpy(cache_words,&cache,sizeof cache);std::memcpy(result,&r,sizeof r);events[16]=h.events;return unsigned(status);
}
