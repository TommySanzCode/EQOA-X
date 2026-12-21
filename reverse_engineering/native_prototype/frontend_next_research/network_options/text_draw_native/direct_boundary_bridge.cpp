// Test-only direct API entry points. No temporary Plan hides caller aliases.
#include "draw.hpp"
#include <cstddef>
#include <cstring>
using namespace eqoa::ntgui_text_draw;
extern "C" __declspec(dllexport) uint32_t direct_prepare(State* state,const uint8_t* text,size_t size,const Request* request,Plan* output){
    return uint32_t(prepare(*state,{text,size},*request,*output));
}
extern "C" __declspec(dllexport) uint32_t direct_measure(State* state,const uint8_t* font,size_t font_size,const uint8_t* text,size_t text_size,uint32_t scale,int32_t spacing,eqoa::ntgui_text::Measure* output){
    float f;std::memcpy(&f,&scale,4);
    return uint32_t(measure(*state,{font,font_size},{text,text_size},f,spacing,*output));
}
extern "C" __declspec(dllexport) void direct_layout(uint32_t* out){
    const uint32_t values[]={sizeof(State),alignof(State),sizeof(Request),alignof(Request),sizeof(Plan),alignof(Plan),sizeof(eqoa::ntgui_text::Measure),
        offsetof(Plan,data),offsetof(Plan,bytes),offsetof(Plan,scale),offsetof(Plan,pixel_spacing),offsetof(Plan,x),offsetof(Plan,y)};
    std::memcpy(out,values,sizeof values);
}
