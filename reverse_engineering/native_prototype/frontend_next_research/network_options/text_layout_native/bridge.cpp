#include "text.hpp"
#include <cstring>
using namespace eqoa::ntgui_text;
extern "C" __declspec(dllexport) uint32_t text_measure(const uint8_t*font,size_t fn,const uint8_t*text,size_t tn,uint32_t scale,int32_t spacing,Measure*out){
    float f;std::memcpy(&f,&scale,4);return uint32_t(measure({font,fn},{text,tn},f,spacing,*out));
}
extern "C" __declspec(dllexport) uint32_t text_layout(const uint8_t*font,size_t fn,const uint8_t*text,size_t tn,const uint8_t*end,size_t en,const Layout* p,Result*out){return uint32_t(layout({font,fn},{text,tn},{end,en},*p,*out));}
extern "C" __declspec(dllexport) uint32_t text_alias(const uint8_t*font,size_t fn,uint8_t*text,size_t tn){return uint32_t(measure({font,fn},{text,tn},1,0,*reinterpret_cast<Measure*>(text)));}
extern "C" __declspec(dllexport) uint32_t layout_alias(uint8_t*font,size_t fn,uint8_t*text,size_t tn,uint8_t*end,size_t en,Layout*p,uint32_t where){
    void* dest=where==0?static_cast<void*>(font):where==1?static_cast<void*>(text):where==2?static_cast<void*>(end):static_cast<void*>(p);
    return uint32_t(layout({font,fn},{text,tn},{end,en},*p,*reinterpret_cast<Result*>(dest)));
}
