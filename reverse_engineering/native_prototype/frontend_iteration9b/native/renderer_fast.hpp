#ifndef EQOA_FRONTEND_RENDERER_FAST_HPP
#define EQOA_FRONTEND_RENDERER_FAST_HPP
#include "gs_math.hpp"
#include <cstdint>

namespace eqoa_frontend { namespace renderer_fast {
// Bounded integer rearrangements of gs_math, kept local to the software
// renderer. All products are at most 65025 in magnitude. No signed negative
// shift, floating arithmetic or 64-bit division is required in these stages.
inline int floor128(int n){return n>=0?n/128:-((127-n)/128);}
inline int floor16(int n){return n>=0?n/16:-((15-n)/16);}
inline std::uint8_t clip(int n){return std::uint8_t(n<0?0:n>255?255:n);}
inline std::uint8_t mod(std::uint8_t t,std::uint8_t v){return clip((int(t)*v)/128);}
inline gs_math::Rgba8 modulate(gs_math::Rgba8 t,gs_math::Rgba8 v){return {mod(t.r,v.r),mod(t.g,v.g),mod(t.b,v.b),mod(t.a,v.a)};}
inline int blend_channel(int s,int d,std::uint8_t a){return d+floor128((s-d)*int(a));}
constexpr int nibble(std::uint64_t matrix,unsigned i){return int((matrix>>(i*4))&7)<4?int((matrix>>(i*4))&7):int((matrix>>(i*4))&7)-8;}
constexpr std::uint64_t matrix0=UINT64_C(0x2031312020313120),matrix1=UINT64_C(0x6071243571603524);
#define EQOA_DITHER_ROW(m) {nibble(m,0),nibble(m,1),nibble(m,2),nibble(m,3),nibble(m,4),nibble(m,5),nibble(m,6),nibble(m,7),nibble(m,8),nibble(m,9),nibble(m,10),nibble(m,11),nibble(m,12),nibble(m,13),nibble(m,14),nibble(m,15)}
static constexpr std::int8_t dither_table[2][16]={EQOA_DITHER_ROW(matrix0),EQOA_DITHER_ROW(matrix1)};
#undef EQOA_DITHER_ROW
inline int dither(int x,int y,bool material){return dither_table[material?1:0][(unsigned(y)&3)*4+(unsigned(x)&3)];}
inline std::uint8_t quantize(int channel,int d){return std::uint8_t(clip(channel+d)&248);}
inline std::uint32_t pack(gs_math::Rgba8 c){return (std::uint32_t(c.a)<<24)|(std::uint32_t(c.r)<<16)|(std::uint32_t(c.g)<<8)|c.b;}
template<bool Blend> inline void shade(std::uint32_t& pixel,gs_math::Rgba8 s,int d){
    if(!Blend&&s.a<=64)return;
    const int r=Blend?blend_channel(s.r,std::uint8_t(pixel>>16),s.a):s.r;
    const int g=Blend?blend_channel(s.g,std::uint8_t(pixel>>8),s.a):s.g;
    const int b=Blend?blend_channel(s.b,std::uint8_t(pixel),s.a):s.b;
    pixel=(std::uint32_t(s.a&128)<<24)|(std::uint32_t(quantize(r,d))<<16)|(std::uint32_t(quantize(g,d))<<8)|quantize(b,d);
}
inline std::uint8_t lerp_channel(std::uint8_t a,std::uint8_t b,std::uint8_t f){return std::uint8_t(int(a)+floor16((int(b)-a)*int(f)));}
inline gs_math::Rgba8 lerp(gs_math::Rgba8 a,gs_math::Rgba8 b,std::uint8_t f){return {lerp_channel(a.r,b.r,f),lerp_channel(a.g,b.g,f),lerp_channel(a.b,b.b,f),lerp_channel(a.a,b.a,f)};}
inline gs_math::Rgba8 bilinear(gs_math::Rgba8 a,gs_math::Rgba8 b,gs_math::Rgba8 c,gs_math::Rgba8 d,std::uint8_t x,std::uint8_t y){return lerp(lerp(a,b,x),lerp(c,d,x),y);}
} }
#endif
