#include "properties.hpp"
using namespace eqoa::ntgui_bitmap_properties;
extern "C" __declspec(dllexport) uint32_t native_defaults(uint8_t*p,size_t n,uint32_t cls,uint32_t chain){return uint32_t(defaults({p,n},cls,chain!=0));}
extern "C" __declspec(dllexport) uint32_t native_apply(uint8_t*p,size_t n,uint32_t cls,const Property*input,size_t count,uint32_t chain){return uint32_t(apply({p,n},cls,input,count,chain!=0));}
