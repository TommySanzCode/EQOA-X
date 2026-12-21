#include "raster.hpp"
#include <cstring>
namespace bg=eqoa::network_background_raster_v2;
extern "C" __declspec(dllexport) void background_draw(const bg::Source* s,const bg::Context* c,const bg::Target* t,bg::Result* out) {*out=bg::draw(*s,*c,*t);}
extern "C" __declspec(dllexport) void background_sample(const bg::Source* s,uint32_t strip,int32_t u,int32_t v,bg::Sample* out) {*out=bg::sample(*s,strip,u,v);}
extern "C" __declspec(dllexport) void background_shade(const uint8_t* in,uint8_t* out,size_t count) {
    for(size_t i=0;i<count;++i) {
        bg::Color t,c,d;std::memcpy(t.c,in+i*12,4);std::memcpy(c.c,in+i*12+4,4);std::memcpy(d.c,in+i*12+8,4);
        const auto v=bg::shade(t,c,d);std::memcpy(out+i*4,v.c,4);
    }
}
