#include "pane.hpp"
#include <cstring>
#include <limits>

namespace eqoa::network_pane {
namespace {
std::int64_t floor_div(std::int64_t n,std::int64_t d) noexcept {const auto q=n/d,r=n%d;return q-(r<0);}
std::uint8_t sat(std::int64_t n) noexcept {return std::uint8_t(n<0?0:n>255?255:n);}
bool range(const void* p,std::size_t n) noexcept {return p&&n&&n<=std::numeric_limits<std::uintptr_t>::max()-reinterpret_cast<std::uintptr_t>(p);}
bool overlap(const void* a,std::size_t an,const void* b,std::size_t bn) noexcept {const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<y+bn&&y<x+an;}
Color interpolate(Color a,Color b,std::int32_t p,std::int32_t extent) noexcept {
    Color out;
    for(unsigned k=0;k<4;++k)out.c[k]=extent?std::uint8_t((std::int64_t(b.c[k])*p+std::int64_t(a.c[k])*(extent-p))/extent):std::uint8_t((unsigned(a.c[k])+b.c[k])>>1);
    return out;
}
Color color(const Input& in,std::int32_t x,std::int32_t y) noexcept {
    Color top=interpolate(in.corners[0],in.corners[1],x,in.width16);
    Color bottom=interpolate(in.corners[2],in.corners[3],x,in.width16);
    top.c[3]=std::uint8_t(unsigned(top.c[3])*in.opacity/255);
    bottom.c[3]=std::uint8_t(unsigned(bottom.c[3])*in.opacity/255);
    return interpolate(top,bottom,y,in.height16);
}
bool supported(const Context& c) noexcept {
    return c.origin_x16<=65535&&c.origin_y16<=65535&&c.left<2048&&c.top<2048&&c.right<2048&&c.bottom<2048&&
        c.frame_psm==0&&c.frame_mask==0&&c.primitive==0x14d&&c.colclamp==1&&c.pabe==0&&c.fba==0&&c.dthe==0&&c.test==0x0d&&c.alpha==0x8000000044ULL;
}
struct Point{std::int32_t x,y;};
Point point(const Vertex& v,const Context& c) noexcept{return {std::int32_t(v.x16)-std::int32_t(c.origin_x16),std::int32_t(v.y16)-std::int32_t(c.origin_y16)};}
std::int64_t edge(Point a,Point b,Point p) noexcept{return std::int64_t(b.x-a.x)*(p.y-a.y)-std::int64_t(b.y-a.y)*(p.x-a.x);}
bool top_left(Point a,Point b) noexcept{return b.y<a.y||(b.y==a.y&&b.x>a.x);}
std::int32_t min3(std::int32_t a,std::int32_t b,std::int32_t c) noexcept{return a<b?(a<c?a:c):(b<c?b:c);}
std::int32_t max3(std::int32_t a,std::int32_t b,std::int32_t c) noexcept{return a>b?(a>c?a:c):(b>c?b:c);}
std::int32_t clamp(std::int32_t n,std::int32_t lo,std::int32_t hi) noexcept{return n<lo?lo:n>hi?hi:n;}
void triangle(const Vertex& va,const Vertex& vb0,const Vertex& vc0,const Context& ctx,const Target& target,Result& out) noexcept {
    const Vertex* vb=&vb0;const Vertex* vc=&vc0;
    const Point a=point(va,ctx);Point b=point(*vb,ctx),c=point(*vc,ctx);
    auto area=edge(a,b,c);if(!area){++out.degenerate_triangles;return;}
    if(area<0){const auto* tmp=vb;vb=vc;vc=tmp;const Point p=b;b=c;c=p;area=-area;}
    const auto left=clamp(std::int32_t(-floor_div(-std::int64_t(min3(a.x,b.x,c.x)),16)),std::int32_t(ctx.left),std::int32_t(target.width));
    const auto top=clamp(std::int32_t(-floor_div(-std::int64_t(min3(a.y,b.y,c.y)),16)),std::int32_t(ctx.top),std::int32_t(target.height));
    const auto right=clamp(std::int32_t(floor_div(max3(a.x,b.x,c.x),16)),-1,std::int32_t(ctx.right<target.width?ctx.right:target.width-1));
    const auto bottom=clamp(std::int32_t(floor_div(max3(a.y,b.y,c.y),16)),-1,std::int32_t(ctx.bottom<target.height?ctx.bottom:target.height-1));
    if(left>right||top>bottom){++out.clipped_triangles;return;}
    const bool ea=top_left(b,c),eb=top_left(c,a),ec=top_left(a,b);
    for(auto y=top;y<=bottom;++y)for(auto x=left;x<=right;++x){
        const Point p{x*16,y*16};const auto wa=edge(b,c,p),wb=edge(c,a,p),wc=edge(a,b,p);
        if(wa<0||(!wa&&!ea)||wb<0||(!wb&&!eb)||wc<0||(!wc&&!ec))continue;
        Color source,old;
        // Authored rational Gouraud interpolation. Original GS coverage and
        // interpolation rounding are separate from the proved vertex bytes.
        for(unsigned k=0;k<4;++k)source.c[k]=std::uint8_t((std::int64_t(va.color.c[k])*wa+std::int64_t(vb->color.c[k])*wb+std::int64_t(vc->color.c[k])*wc)/area);
        // TEST0x0d: ATE=1, ATST=GREATER, AREF=0, AFAIL=KEEP.
        // Reject alpha zero before any framebuffer write, including alpha.
        if(!source.c[3])continue;
        auto* dst=target.data+std::size_t(y)*target.stride_bytes+std::size_t(x)*4;std::memcpy(old.c,dst,4);
        const auto result=blend(source,old);std::memcpy(dst,result.c,4);++out.pixels_written;
    }
}
}
Status generate(const Input& in,Fan& out) noexcept {
    if(in.width16<0||in.height16<0||in.width16>32767||in.height16>32767||in.x16< -65535||in.x16>65535||in.y16< -65535||in.y16>65535||in.bias16< -65535||in.bias16>65535||in.origin_x16>65535||in.origin_y16>65535||in.opacity>255)return Status::UnsupportedPane;
    if(in.edge_width16)return Status::UnsupportedPane;
    for(unsigned k=0;k<4;++k)if(in.margins16[k]||in.corner_shape[k])return Status::UnsupportedPane;
    const auto hx=in.width16>>1,hy=in.height16>>1;
    // Odd dimensions preserve the source's arithmetic halves: the right and
    // bottom coordinates are twice the half-size, not silently rounded up.
    const std::int32_t xy[14][2]={{hx,hy},{hx+hx,0},{hx+hx,0},{hx+hx,0},{hx+hx,hy+hy},{hx+hx,hy+hy},{hx+hx,hy+hy},{0,hy+hy},{0,hy+hy},{0,hy+hy},{0,0},{0,0},{0,0},{hx+hx,0}};
    Fan result;
    for(unsigned i=0;i<14;++i){
        result.vertex[i].x16=std::uint16_t(xy[i][0]+in.x16+in.bias16+std::int32_t(in.origin_x16));
        result.vertex[i].y16=std::uint16_t(xy[i][1]+in.y16+in.bias16+std::int32_t(in.origin_y16));
        result.vertex[i].color=color(in,xy[i][0],xy[i][1]);
    }
    out=result;return Status::Ok;
}
Color blend(Color source,Color destination) noexcept {
    Color out;for(unsigned k=0;k<3;++k)out.c[k]=sat(destination.c[k]+floor_div((std::int64_t(source.c[k])-destination.c[k])*source.c[3],128));
    out.c[3]=source.c[3];return out;
}
Result draw(const Fan& fan,const Context& ctx,const Target& target) noexcept {
    Result out;
    if(!range(target.data,target.bytes)||!target.width||!target.height||target.width>2048||target.height>2048||target.stride_bytes<std::uint64_t(target.width)*4)return out;
    const auto needed=std::uint64_t(target.height-1)*target.stride_bytes+std::uint64_t(target.width)*4;
    if(needed>target.bytes){out.status=Status::BufferTooSmall;return out;}
    if(overlap(target.data,target.bytes,&fan,sizeof(fan))||overlap(target.data,target.bytes,&ctx,sizeof(ctx))||overlap(target.data,target.bytes,&target,sizeof(target)))return out;
    if(!supported(ctx)){out.status=Status::UnsupportedContext;return out;}
    if(std::memcmp(&fan.vertex[1],&fan.vertex[13],sizeof(Vertex))){out.status=Status::UnsupportedGeometry;return out;}
    out.status=Status::Ok;
    if(ctx.left>ctx.right||ctx.top>ctx.bottom||ctx.left>=target.width||ctx.top>=target.height)return out;
    for(unsigned i=1;i<13;++i){++out.triangles;triangle(fan.vertex[0],fan.vertex[i],fan.vertex[i+1],ctx,target,out);}
    return out;
}
}
