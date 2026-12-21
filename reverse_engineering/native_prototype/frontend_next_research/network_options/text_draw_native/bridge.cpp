#include "draw.hpp"
#include <cstring>
using namespace eqoa::ntgui_text_draw;
extern "C" __declspec(dllexport) uint32_t native_prepare(State*state,const uint8_t*text,size_t size,const Request*request,uint32_t*out){
    Plan result;const auto status=prepare(*state,{text,size},*request,result);
    if(status==Status::Ok){out[0]=uint32_t(result.data-text);out[1]=result.bytes;std::memcpy(out+2,&result.scale,4);out[3]=result.pixel_spacing;out[4]=result.x;out[5]=result.y;}
    return uint32_t(status);
}
extern "C" __declspec(dllexport) uint32_t native_measure(State*state,const uint8_t*font,size_t fn,const uint8_t*text,size_t tn,uint32_t scale,int32_t spacing,eqoa::ntgui_text::Measure*out){float f;std::memcpy(&f,&scale,4);return uint32_t(measure(*state,{font,fn},{text,tn},f,spacing,*out));}
