#include "raster.hpp"
#include <cmath>
#include <cstring>
#include <limits>

namespace eqoa::network_font_raster {
namespace {
bool range(const void* p,size_t n) noexcept {
    return p && n && n<=std::numeric_limits<uintptr_t>::max()-reinterpret_cast<uintptr_t>(p);
}
bool overlap(const void* a,size_t an,const void* b,size_t bn) noexcept {
    const auto x=reinterpret_cast<uintptr_t>(a),y=reinterpret_cast<uintptr_t>(b);
    return x<y+bn && y<x+an;
}
int64_t floor_div(int64_t x,int64_t d) noexcept {
    const int64_t q=x/d,r=x%d;
    return q-(r<0);
}
uint8_t saturate(int64_t v) noexcept { return uint8_t(v<0?0:(v>255?255:v)); }
int32_t clamp(int32_t v,int32_t lo,int32_t hi) noexcept { return v<lo?lo:(v>hi?hi:v); }
Status validate_cell(const Cell& c) noexcept {
    if(!range(c.packed,c.packed_bytes)||!range(c.palette,c.palette_bytes))return Status::InvalidOwnedInput;
    if(!c.glyph_width||!c.glyph_height||c.glyph_width>126||c.glyph_height>126 ||
       c.width!=((c.glyph_width+9)&~7u)||c.height!=((c.glyph_height+5)&~3u) ||
       c.atlas_x>=128||c.atlas_y>=128||c.width>128-c.atlas_x||c.height>128-c.atlas_y)
        return Status::InvalidCell;
    if(c.packed_bytes<size_t(c.width)*c.height/2||c.palette_bytes<64)return Status::BufferTooSmall;
    return Status::Ok;
}
uint64_t clamp_word(const Cell& c) noexcept {
    return 10|(uint64_t(c.atlas_x)<<4)|(uint64_t(c.atlas_x+c.glyph_width+1)<<14)|
        (uint64_t(c.atlas_y)<<24)|(uint64_t(c.atlas_y+c.glyph_height+1)<<34);
}
Color texel(const Cell& c,int32_t x,int32_t y) noexcept {
    x=clamp(x,int32_t(c.atlas_x),int32_t(c.atlas_x+c.glyph_width+1))-int32_t(c.atlas_x);
    y=clamp(y,int32_t(c.atlas_y),int32_t(c.atlas_y+c.glyph_height+1))-int32_t(c.atlas_y);
    const size_t index=size_t(y)*c.width+uint32_t(x);
    const unsigned nibble=(c.packed[index/2]>>((index&1)*4))&15;
    Color out;std::memcpy(out.c,c.palette+nibble*4,4);return out;
}
Color filtered(const Cell& c,int32_t u,int32_t v) noexcept {
    const int64_t sx=int64_t(u)-32768,sy=int64_t(v)-32768;
    const int32_t x=int32_t(floor_div(sx,65536)),y=int32_t(floor_div(sy,65536));
    const int64_t fx=(sx-int64_t(x)*65536)/4096,fy=(sy-int64_t(y)*65536)/4096;
    const Color a=texel(c,x,y),b=texel(c,x+1,y),d=texel(c,x,y+1),e=texel(c,x+1,y+1);
    Color out;
    for(unsigned k=0;k<4;++k) {
        const int64_t top=a.c[k]+floor_div((int64_t(b.c[k])-a.c[k])*fx,16);
        const int64_t bottom=d.c[k]+floor_div((int64_t(e.c[k])-d.c[k])*fx,16);
        out.c[k]=uint8_t(top+floor_div((bottom-top)*fy,16));
    }
    return out;
}
bool supported(const Context& c) noexcept {
    return c.origin_x16<=65535&&c.origin_y16<=65535&&c.left<2048&&c.top<2048&&c.right<2048&&c.bottom<2048&&
        c.frame_psm==0&&c.frame_mask==0&&c.texture_psm==0x14&&c.palette_psm==0&&
        c.atlas_width==128&&c.atlas_height==128&&c.primitive==0x5d&&c.tfx==0&&c.tcc==1&&
        c.colclamp==1&&c.pabe==0&&c.fba==0&&c.dthe==0&&c.tex1==0x60&&c.test==0&&c.alpha==0x44;
}
bool supported(const network_font::Output& fan,const Cell& cell,const Context& c) noexcept {
    if(fan.gif_tag!=0x302ec0000000800cULL||fan.gif_registers!=0x512||fan.clamp!=clamp_word(cell)||
       std::memcmp(&fan.vertex[1],&fan.vertex[11],sizeof(fan.vertex[0])))return false;
    for(const auto& v:fan.vertex) {
        if(network_font::bits(v.stq[2])!=0x3f800000||v.stq[3]!=0||v.xyz[0]>65535||v.xyz[1]>65535||v.xyz[3])return false;
        for(unsigned k=0;k<2;++k) {
            if(!std::isfinite(v.stq[k])||v.stq[k]<-16||v.stq[k]>16)return false;
            // Q1 source uploads emit integer atlas texel coordinates / 128.
            const float texel_coordinate=v.stq[k]*128.0f;
            if(texel_coordinate!=float(int32_t(texel_coordinate)))return false;
        }
        for(unsigned k=0;k<4;++k)if(v.rgba[k]!=c.current.c[k])return false;
    }
    return true;
}
struct Point { int32_t x,y; };
Point point(const network_font::Vertex& v,const Context& c) noexcept {
    return {int32_t(v.xyz[0])-int32_t(c.origin_x16),int32_t(v.xyz[1])-int32_t(c.origin_y16)};
}
int64_t edge(Point a,Point b,Point p) noexcept {
    return int64_t(b.x-a.x)*(p.y-a.y)-int64_t(b.y-a.y)*(p.x-a.x);
}
bool top_left(Point a,Point b) noexcept { return b.y<a.y||(b.y==a.y&&b.x>a.x); }
int32_t minimum(int32_t a,int32_t b,int32_t c) noexcept { return a<b?(a<c?a:c):(b<c?b:c); }
int32_t maximum(int32_t a,int32_t b,int32_t c) noexcept { return a>b?(a>c?a:c):(b>c?b:c); }
void triangle(const network_font::Vertex& va,const network_font::Vertex& vb0,const network_font::Vertex& vc0,
              const Cell& cell,const Context& context,const Target& target,Result& out) noexcept {
    const auto* vb=&vb0;const auto* vc=&vc0;
    const Point a=point(va,context);Point b=point(*vb,context),c=point(*vc,context);
    int64_t area=edge(a,b,c);
    if(!area){++out.degenerate_triangles;return;}
    if(area<0){const auto* swap=vb;vb=vc;vc=swap;const Point p=b;b=c;c=p;area=-area;}
    // Integer pixel locations with top/left ownership, following the reference
    // scanline's ceil edges. This is a documented model, not GS coverage proof.
    int32_t left=int32_t(-floor_div(-int64_t(minimum(a.x,b.x,c.x)),16));
    int32_t top=int32_t(-floor_div(-int64_t(minimum(a.y,b.y,c.y)),16));
    int32_t right=int32_t(floor_div(maximum(a.x,b.x,c.x),16));
    int32_t bottom=int32_t(floor_div(maximum(a.y,b.y,c.y),16));
    left=clamp(left,int32_t(context.left),int32_t(target.width));
    top=clamp(top,int32_t(context.top),int32_t(target.height));
    right=clamp(right,-1,int32_t(context.right<target.width?context.right:target.width-1));
    bottom=clamp(bottom,-1,int32_t(context.bottom<target.height?context.bottom:target.height-1));
    if(left>right||top>bottom){++out.clipped_triangles;return;}
    const bool ea=top_left(b,c),eb=top_left(c,a),ec=top_left(a,b);
    for(int32_t y=top;y<=bottom;++y)for(int32_t x=left;x<=right;++x) {
        const Point p{x*16,y*16};const int64_t wa=edge(b,c,p),wb=edge(c,a,p),wc=edge(a,b,p);
        if(wa<0||(!wa&&!ea)||wb<0||(!wb&&!eb)||wc<0||(!wc&&!ec))continue;
        // Authored exact rational affine interpolation of source integer texel
        // vertices, truncated to 16.16. GS/ST lane rounding remains unproven.
        // Inside weights sum to area; |UV16|<=2^27 and area<2^33, so each
        // product and every partial sum fit signed 64-bit arithmetic.
        const int64_t s=int64_t(va.stq[0]*8388608.0f)*wa+int64_t(vb->stq[0]*8388608.0f)*wb+int64_t(vc->stq[0]*8388608.0f)*wc;
        const int64_t t=int64_t(va.stq[1]*8388608.0f)*wa+int64_t(vb->stq[1]*8388608.0f)*wb+int64_t(vc->stq[1]*8388608.0f)*wc;
        uint8_t* dst=target.data+size_t(y)*target.stride_bytes+size_t(x)*4;
        Color old;std::memcpy(old.c,dst,4);
        const Color color=shade(filtered(cell,int32_t(s/area),int32_t(t/area)),context.current,old);
        std::memcpy(dst,color.c,4);++out.pixels_written;
    }
}
}
Sample sample(const Cell& c,int32_t u,int32_t v) noexcept {
    Sample out;out.status=validate_cell(c);if(out.status==Status::Ok)out.color=filtered(c,u,v);return out;
}
Color shade(Color texture,Color current,Color destination) noexcept {
    Color source,out;
    for(unsigned k=0;k<4;++k)source.c[k]=saturate(uint32_t(texture.c[k])*current.c[k]/128);
    for(unsigned k=0;k<3;++k)out.c[k]=saturate(destination.c[k]+floor_div((int64_t(source.c[k])-destination.c[k])*source.c[3],128));
    out.c[3]=source.c[3];return out;
}
Result draw(const network_font::Output& fan,const Cell& cell,const Context& context,const Target& target) noexcept {
    Result out;
    if(!range(target.data,target.bytes))return out;
    out.status=validate_cell(cell);if(out.status!=Status::Ok)return out;
    if(!target.width||!target.height||target.width>2048||target.height>2048||target.stride_bytes<uint64_t(target.width)*4){out.status=Status::InvalidOwnedInput;return out;}
    const uint64_t required=uint64_t(target.height-1)*target.stride_bytes+uint64_t(target.width)*4;
    if(required>target.bytes){out.status=Status::BufferTooSmall;return out;}
    if(overlap(target.data,target.bytes,cell.packed,cell.packed_bytes)||overlap(target.data,target.bytes,cell.palette,cell.palette_bytes)||
       overlap(target.data,target.bytes,&cell,sizeof(cell))||overlap(target.data,target.bytes,&target,sizeof(target))||
       overlap(target.data,target.bytes,&fan,sizeof(fan))||overlap(target.data,target.bytes,&context,sizeof(context))) {out.status=Status::InvalidOwnedInput;return out;}
    if(!supported(context)){out.status=Status::UnsupportedContext;return out;}
    if(!supported(fan,cell,context)){out.status=Status::UnsupportedGeometry;return out;}
    out.status=Status::Ok;
    if(context.left>context.right||context.top>context.bottom||context.left>=target.width||context.top>=target.height)return out;
    for(unsigned n=1;n<11;++n){++out.triangles;triangle(fan.vertex[0],fan.vertex[n],fan.vertex[n+1],cell,context,target,out);}
    return out;
}
}
