// SPDX-License-Identifier: GPL-3.0-or-later
// Exact table form of color_evidence/ipu_color.cpp's pinned PCSX2 IPU model.
// It changes evaluation reuse only; decoder and source color policy are intact.
#include "movie_color_frame.hpp"
namespace eqoa_frontend { namespace movie_color {
namespace {
constexpr int floor_div(int v,int d){return v>=0?v/d:-((-v+d-1)/d);}
constexpr int clip(int v){return v<0?0:(v>255?255:v);}
// For byte inputs: luminance0..556, red chroma-408..404, green
// chroma-307..308, blue chroma-516..511. Every channel sum lies in
// [-516,1067], so the final rounded/clipped lookup needs exactly1584 bytes.
struct Tables {
    std::int16_t lum[256]{},red[256]{},green_v[256]{},green_u[256]{},blue[256]{};
    std::uint8_t rounded[1584]{};
    constexpr Tables(){
        for(int i=0;i<256;++i){
            lum[i]=std::int16_t(floor_div(149*(i<16?0:i-16),64));
            red[i]=std::int16_t(floor_div(204*(i-128),64));
            green_v[i]=std::int16_t(floor_div(-104*(i-128),64));
            green_u[i]=std::int16_t(floor_div(-50*(i-128),64));
            blue[i]=std::int16_t(floor_div(258*(i-128),64));
        }
        for(int i=0;i<1584;++i)rounded[i]=std::uint8_t(clip(floor_div(i-516+1,2)));
    }
};
constexpr Tables tables{};
static_assert(sizeof(Tables)==4144,"Fixed read-only conversion table size");
inline std::uint32_t pixel(std::uint8_t y,int r,int g,int b){
    const int l=tables.lum[y]+516;
    return 0x80000000u|(std::uint32_t(tables.rounded[l+r])<<16)|
        (std::uint32_t(tables.rounded[l+g])<<8)|tables.rounded[l+b];
}
}
std::uint32_t ipu_csc_argb(std::uint8_t y,std::uint8_t cb,std::uint8_t cr){
    return pixel(y,tables.red[cr],tables.green_v[cr]+tables.green_u[cb],tables.blue[cb]);
}
bool ipu_csc_frame_640x448(const std::uint8_t* y,const std::uint8_t* cb,
                         const std::uint8_t* cr,std::uint32_t* argb){
    if(!y||!cb||!cr||!argb)return false;
    for(unsigned row=0;row<224;++row){
        const auto* y0=y+row*1280;
        const auto* y1=y0+640;
        auto* out0=argb+row*1280;
        auto* out1=out0+640;
        for(unsigned x=0;x<320;++x){
            const unsigned c=row*320+x;
            const unsigned u=cb[c],v=cr[c];
            const int r=tables.red[v],g=tables.green_v[v]+tables.green_u[u],b=tables.blue[u];
            out0[x*2]=pixel(y0[x*2],r,g,b);
            out0[x*2+1]=pixel(y0[x*2+1],r,g,b);
            out1[x*2]=pixel(y1[x*2],r,g,b);
            out1[x*2+1]=pixel(y1[x*2+1],r,g,b);
        }
    }
    return true;
}
}}
