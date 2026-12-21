#include "gs_math.hpp"

namespace eqoa_frontend { namespace gs_math {
namespace {
// Explicit floor division, including negative values: no dependence on the
// implementation-defined result of right-shifting a negative signed integer.
int floor_div(int a,int d) { const int64_t n=a;return static_cast<int>(n>=0?n/d:-((-n+d-1)/d)); }
uint8_t clip_byte(int a) { return static_cast<uint8_t>(a<0?0:a>255?255:a); }
float mul32(float a,float b) { volatile float c=a*b;return c; }
float add32(float a,float b) { volatile float c=a+b;return c; }
float div32(float a,float b) { volatile float c=a/b;return c; }
uint8_t vertex_channel(float vertex,uint8_t layer,bool half) {
    float material=mul32(mul32(static_cast<float>(layer),0.0039215688593685626984f),128.0f);
    if(half)material=mul32(material,0.5f);
    return clip_byte(static_cast<int>(mul32(vertex,material)));
}
uint8_t mod(uint8_t t,uint8_t v) { return clip_byte((int(t)*int(v))/128); }
uint8_t lerp4(uint8_t a,uint8_t b,uint8_t f) {
    return static_cast<uint8_t>(int(a)+floor_div((int(b)-int(a))*int(f),16));
}
Rgba8 lerp(Rgba8 a,Rgba8 b,uint8_t f) {
    return Rgba8{lerp4(a.r,b.r,f),lerp4(a.g,b.g,f),lerp4(a.b,b.b,f),lerp4(a.a,b.a,f)};
}
}

Rgba8 vertex_rgba(RgbaF vertex,Rgba8 layer,unsigned blend) {
    return Rgba8{vertex_channel(vertex.r,layer.r,false),vertex_channel(vertex.g,layer.g,false),
                 vertex_channel(vertex.b,layer.b,false),vertex_channel(vertex.a,layer.a,blend!=0)};
}
Rgba8 modulate(Rgba8 t,Rgba8 v) { return Rgba8{mod(t.r,v.r),mod(t.g,v.g),mod(t.b,v.b),mod(t.a,v.a)}; }
uint8_t solid_black_alpha(float opacity) {
    float material=mul32(mul32(255.0f,0.0039215688593685626984f),255.0f);
    material=mul32(material,0.5f);
    return static_cast<uint8_t>(static_cast<int>(mul32(opacity,material)));
}
Rgba8 solid_rgba(RgbaF vertex,unsigned blend) {
    const float material=mul32(mul32(255.0f,0.0039215688593685626984f),255.0f);
    const float alpha_material=blend==0?material:mul32(material,0.5f);
    return {clip_byte(static_cast<int>(mul32(vertex.r,material))),clip_byte(static_cast<int>(mul32(vertex.g,material))),
            clip_byte(static_cast<int>(mul32(vertex.b,material))),clip_byte(static_cast<int>(mul32(vertex.a,alpha_material)))};
}
int blend3_channel(int source,int destination,uint8_t alpha) {
    return destination+floor_div((source-destination)*int(alpha),128);
}
int dither_value(int x,int y,bool material_dither) {
    const uint64_t matrix=material_dither ? UINT64_C(0x6071243571603524) : UINT64_C(0x2031312020313120);
    const unsigned shift=4*((static_cast<unsigned>(y)&3)*4+(static_cast<unsigned>(x)&3));
    const int n=static_cast<int>((matrix>>shift)&7);
    return n<4?n:n-8;
}
Rgba8 quantize16(int r,int g,int b,uint8_t a,int x,int y,bool material_dither) {
    const int d=dither_value(x,y,material_dither);
    return Rgba8{static_cast<uint8_t>(clip_byte(r+d)&248),static_cast<uint8_t>(clip_byte(g+d)&248),
                 static_cast<uint8_t>(clip_byte(b+d)&248),static_cast<uint8_t>(a&128)};
}
Fragment shade_fragment(Rgba8 s,Rgba8 d,unsigned blend,int x,int y,bool material_dither) {
    if(blend==0) {
        if(s.a<=64)return Fragment{false,d};
        return Fragment{true,quantize16(s.r,s.g,s.b,s.a,x,y,material_dither)};
    }
    return Fragment{true,quantize16(blend3_channel(s.r,d.r,s.a),blend3_channel(s.g,d.g,s.a),
                                   blend3_channel(s.b,d.b,s.a),s.a,x,y,material_dither)};
}
LinearFootprint linear_footprint(int32_t u16,int32_t v16) {
    const int u=u16-32768,v=v16-32768;
    const int x=floor_div(u,65536),y=floor_div(v,65536);
    return LinearFootprint{x,y,static_cast<uint8_t>((int64_t(u)-int64_t(x)*65536)/4096),
                              static_cast<uint8_t>((int64_t(v)-int64_t(y)*65536)/4096)};
}
Rgba8 bilinear4(Rgba8 c00,Rgba8 c10,Rgba8 c01,Rgba8 c11,uint8_t fx,uint8_t fy) {
    return lerp(lerp(c00,c10,fx),lerp(c01,c11,fx),fy);
}
int repeat_index(int coordinate,int extent) { const int r=coordinate%extent;return r<0?r+extent:r; }
int clamp_index(int coordinate,int extent) { return coordinate<0?0:coordinate>=extent?extent-1:coordinate; }
int coverage_first(int32_t coordinate4) {
    const int64_t c=coordinate4;
    return static_cast<int>(c>=0?(c+15)/16:-((-c)/16));
}
Axis host_binary32_axis(float position,float extent,bool vertical,
                       int source_start,int source_extent,bool flipped) {
    Axis axis={};
    if(!(position>=-1024.0f&&position<=2047.0f&&extent>0.0f&&extent<=3071.0f) ||
       source_start<-8192||source_start>8192||source_extent<1||source_extent>8192)return axis;
    const float half=vertical?224.0f:320.0f;
    const float inv=div32(1.0f,half);
    const float input[2]={position,add32(position,extent)};
    if(input[1]>2047.0f)return axis;
    int32_t projected[2];
    for(int i=0;i<2;++i) {
        const float centered=add32(add32(input[i],-half),0.5f);
        const float normalized=mul32(centered,vertical?-inv:inv);
        const float screen=add32(mul32(normalized,vertical?-half:half),2048.0f);
        projected[i]=static_cast<int32_t>(mul32(screen,16.0f))-static_cast<int32_t>((2048.0f-half)*16.0f);
    }
    if(projected[1]<=projected[0])return axis;
    axis.start4=projected[0];axis.end4=projected[1];
    axis.first=coverage_first(axis.start4);axis.last=coverage_first(axis.end4);
    axis.source_start16=(flipped?source_start+source_extent:source_start)*65536;
    axis.source_end16=(flipped?source_start:source_start+source_extent)*65536;
    axis.valid=true;return axis;
}
int32_t affine_texel16(const Axis& axis,int pixel) {
    const int64_t width=int64_t(axis.end4)-axis.start4;
    const int64_t offset=int64_t(pixel)*16-axis.start4;
    const int64_t delta=int64_t(axis.source_end16)-axis.source_start16;
    return static_cast<int32_t>((int64_t(axis.source_start16)*width+offset*delta)/width);
}
} }
