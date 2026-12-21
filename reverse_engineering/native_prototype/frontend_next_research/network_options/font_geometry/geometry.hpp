#pragma once
#include <cstdint>
#include <cstring>
#include <cmath>
#include <initializer_list>

// NTGUI2 0x18b9b8, cached glyph geometry only. Independent research adapter;
// no font replacement, packet allocator, GS rasterizer, or runtime ownership.
namespace eqoa::network_font {
struct Vec { float v[4]{}; };
struct Matrix { Vec column[4]{}; };
struct Input {
    int16_t metric[8]{};
    uint16_t width=26,height=26,cell_width=32,cell_height=28,atlas_width=128;
    uint16_t tw=7,th=7,slot=0;
    float face_x=1,face_y=1;
    Matrix glyph{},projection{};
    Vec position{},color{};
    int32_t advance_override=0;
    float extra_advance=0;
};
struct Vertex { float stq[4]{}; uint32_t rgba[4]{},xyz[4]{}; };
struct Output {
    Vertex vertex[12]{};
    Vec position{};
    uint64_t clamp=0,gif_tag=0x302ec0000000800cULL,gif_registers=0x512;
};
inline uint32_t bits(float x) { uint32_t r;std::memcpy(&r,&x,4);return r; }
inline uint32_t to_integer(float value,unsigned fraction=0) {
    value*=float(uint32_t(1)<<fraction);
    const uint32_t word=bits(value);
    if((word&0x7f800000)>=0x4f000000)return word>>31?0x80000000:0x7fffffff;
    return uint32_t(int32_t(value));
}
inline int sign(float x) { const uint32_t w=bits(x);return !(w&0x7fffffff)?0:(w>>31?-1:1); }
inline Vec affine(const Matrix& a,float x,float y) {
    Vec result;
    for(unsigned i=0;i<4;++i) {
        const float origin=a.column[3].v[i]+0.0f;
        const float mx=a.column[0].v[i]*x;
        const float acc=origin+mx;
        const float my=a.column[1].v[i]*y;
        result.v[i]=acc+my;
    }
    return result;
}
inline Matrix identity() { Matrix m;for(unsigned i=0;i<4;++i)m.column[i].v[i]=1;return m; }
inline bool geometry(const Input& in,Output& result) {
    // Authored ownership/domain checks: never reinterpret invalid font records.
    if(!in.cell_width||!in.atlas_width||in.cell_width>in.atlas_width||in.tw>15||in.th>15)return false;
    for(const auto* matrix:{&in.glyph,&in.projection})for(auto c:matrix->column)for(float f:c.v)if(!std::isfinite(f))return false;
    if(!std::isfinite(in.face_x)||!std::isfinite(in.face_y)||!std::isfinite(in.extra_advance))return false;
    for(unsigned i=0;i<4;++i)if(!std::isfinite(in.position.v[i])||!std::isfinite(in.color.v[i]))return false;
    Output out;out.position=in.position;
    const auto& m=in.metric;
    const int slot_x=(in.slot%(in.atlas_width/in.cell_width))*in.cell_width;
    const int slot_y=(in.slot/(in.atlas_width/in.cell_width))*in.cell_height;
    out.clamp=(uint64_t(slot_x)<<4)|(uint64_t(slot_x+1+in.width)<<14)|
        (uint64_t(slot_y)<<24)|(uint64_t(slot_y+1+in.height)<<34)|10;
    const float ux=float(m[0]+slot_x+1),vy=float(m[1]+slot_y+1);
    const float ul=float(m[2]-1)+ux,ur=float(m[3]+1)+ux,ua=float(m[6])+ux;
    const float vt=-float(m[4]+1)+vy,vb=-float(m[5]-1)+vy;
    const float uv[11][2]={{ux,vy},{ux,vt},{ul,vt},{ul,vy},{ul,vb},{ux,vb},{ua,vb},{ur,vb},{ur,vy},{ur,vt},{ua,vt}};
    const float cx=float(m[6])*-0.5f,lx=float(m[2]-1)+cx,rx=float(m[3]+1)+cx,ax=float(m[6])+cx;
    const float ty=-float(m[4]+1),by=-float(m[5]-1);
    const float xy[11][2]={{cx,0},{cx,ty},{lx,ty},{lx,0},{lx,by},{cx,by},{ax,by},{rx,by},{rx,0},{rx,ty},{ax,ty}};
    Matrix work=in.glyph;
    for(auto& c:work.column){c.v[0]*=in.face_x;c.v[1]*=in.face_y;c.v[2]*=1.0f;c.v[3]*=1.0f;}
    const float half=float(in.advance_override?in.advance_override:m[6])*0.5f;
    Vec corner[4]={affine(work,-half,-float(m[4])),affine(work,half,-float(m[4])),affine(work,half,-float(m[5])),affine(work,-half,-float(m[5]))};
    float low=0,high=0,px=corner[3].v[0]-work.column[3].v[0],py=corner[3].v[1]-work.column[3].v[1];
    int previous=sign(py);
    for(const Vec& c:corner) {
        const float x=c.v[0]-work.column[3].v[0],y=c.v[1]-work.column[3].v[1];
        const int current=sign(y);float at=x;bool use=current==0;
        if(current&&previous&&current!=previous){const float p=(x-px)*(0.0f-py);at=px+p/(y-py);use=true;}
        if(use){if(at<low)low=at;if(high<at)high=at;}
        previous=current;px=x;py=y;
    }
    out.position.v[0]=in.position.v[0]-low;
    for(unsigned i=0;i<4;++i)work.column[3].v[i]=out.position.v[i]+work.column[3].v[i];
    const float next=high+in.extra_advance;
    out.position.v[0]=out.position.v[0]+next;
    for(unsigned n=0;n<11;++n) {
        const Vec local=affine(work,xy[n][0],xy[n][1]);Vec projected;
        for(unsigned i=0;i<4;++i){float a=in.projection.column[0].v[i]*local.v[0];a=a+in.projection.column[1].v[i]*local.v[1];a=a+in.projection.column[2].v[i]*local.v[2];projected.v[i]=a+in.projection.column[3].v[i]*local.v[3];}
        if(!std::isfinite(projected.v[3])||projected.v[3]==0)return false;
        const float q=1.0f/projected.v[3];auto& vertex=out.vertex[n];
        vertex.stq[0]=(uv[n][0]*(1.0f/float(1u<<in.tw)))*q;
        vertex.stq[1]=(uv[n][1]*(1.0f/float(1u<<in.th)))*q;
        vertex.stq[2]=q;
        for(unsigned i=0;i<4;++i)vertex.rgba[i]=to_integer(in.color.v[i]*128.0f);
        for(unsigned i=0;i<3;++i)vertex.xyz[i]=to_integer(projected.v[i]*q,i==2?0:4);
    }
    out.vertex[11]=out.vertex[1];result=out;return true;
}
// Source material words, decoded with the preserved GSRegs reference.
struct Material {
    static constexpr uint64_t tex1=0x60,alpha=0x44;
    static constexpr unsigned primitive=0x5d; // fan, Gouraud, textured, alpha blend; STQ coordinates.
    static constexpr unsigned texture_function=0,texture_color_component=1;
    static constexpr bool min_linear=true,mag_linear=true;
    static constexpr unsigned clamp_s=2,clamp_t=2;
    static constexpr uint64_t tex0(uint32_t texture_base,uint32_t palette_base,uint16_t atlas_width,uint16_t psm,uint16_t tw,uint16_t th) {
        return uint64_t(texture_base>>6)|0x2000000000000000ULL|(uint64_t(tw)<<26)|0x400000000ULL|
            (uint64_t(atlas_width>>6)<<14)|(uint64_t(psm)<<20)|(uint64_t(th)<<30)|(uint64_t(palette_base>>6)<<37);
    }
};
}
