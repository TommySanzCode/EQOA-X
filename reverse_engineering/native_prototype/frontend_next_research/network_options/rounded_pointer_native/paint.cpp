#include "paint.hpp"
#include <cstring>
#include <limits>

namespace eqoa::network_pointer {
namespace {
bool range(const void* p,std::size_t n) noexcept {
    return p&&n&&n<=std::numeric_limits<std::uintptr_t>::max()-reinterpret_cast<std::uintptr_t>(p);
}
bool overlap(const void* a,std::size_t an,const void* b,std::size_t bn) noexcept {
    const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);
    return x<y+bn&&y<x+an;
}
bool topology(const Geometry& g) noexcept {
    for(unsigned k=0;k<21;++k){
        const auto count=k==0?14u:k<5?12u:k<17?18u:8u;
        if(g.groups[k].count!=count||g.groups[k].primitive!=(k<5?5u:4u))return false;
    }
    return true;
}
Color lerp(Color a,Color b,std::int32_t p,std::int32_t extent) noexcept {
    Color out;
    for(unsigned k=0;k<4;++k)out.c[k]=extent?std::uint8_t((std::int64_t(b.c[k])*p+std::int64_t(a.c[k])*(extent-p))/extent):std::uint8_t((unsigned(a.c[k])+b.c[k])>>1);
    return out;
}
Color primary(const Palette& p,std::int32_t w,std::int32_t h,std::int32_t x,std::int32_t y) noexcept {
    Color top=lerp(p.primary[0],p.primary[1],x,w),bottom=lerp(p.primary[2],p.primary[3],x,w);
    top.c[3]=std::uint8_t(unsigned(top.c[3])*p.opacity/255);
    bottom.c[3]=std::uint8_t(unsigned(bottom.c[3])*p.opacity/255);
    return lerp(top,bottom,y,h);
}
bool context(const Context& c) noexcept {
    return c.origin_x16<=65535&&c.origin_y16<=65535&&c.left<2048&&c.top<2048&&c.right<2048&&c.bottom<2048&&
        c.frame_psm==0&&c.frame_mask==0&&c.primitive==0x14d&&c.colclamp==1&&c.pabe==0&&c.fba==0&&c.dthe==0&&c.test==0x0d&&c.alpha==0x8000000044ULL;
}
network_pane::Vertex vertex(const Point& p,Color c) noexcept {return {p.x16,p.y16,c};}
void triangle(const Point& a,const Point& b,const Point& c,Color ca,Color cb,Color cc,const Context& ctx,const Target& target,Result& out) noexcept {
    ++out.triangles;
    const auto area=std::int64_t(std::int32_t(b.x16)-a.x16)*(std::int32_t(c.y16)-a.y16)-std::int64_t(std::int32_t(b.y16)-a.y16)*(std::int32_t(c.x16)-a.x16);
    if(!area){++out.degenerate_triangles;return;}
    // Admit exactly one triangle through the frozen, independently reviewed
    // arithmetic. Every other fan triangle contains a repeated center point.
    network_pane::Fan fan;
    fan.vertex[0]=vertex(a,ca);fan.vertex[1]=vertex(b,cb);fan.vertex[2]=vertex(c,cc);
    for(unsigned i=3;i<13;++i)fan.vertex[i]=fan.vertex[0];
    fan.vertex[13]=fan.vertex[1];
    const auto r=network_pane::draw(fan,ctx,target);
    out.pixels_written+=r.pixels_written;out.clipped_triangles+=r.clipped_triangles;
}
}
Status paint(const Input& in,const Geometry& g,const Palette& p,Colors& out) noexcept {
    if(in.width16<0||in.height16<0||in.width16>32767||in.height16>32767||in.x16< -65535||in.x16>65535||in.y16< -65535||in.y16>65535||in.bias16< -65535||in.bias16>65535||in.origin_x16>65535||in.origin_y16>65535||in.bank>1||p.opacity>255||p.mode||!topology(g))return Status::UnsupportedGeometry;
    if(overlap(&out,sizeof(out),&in,sizeof(in))||overlap(&out,sizeof(out),&g,sizeof(g))||overlap(&out,sizeof(out),&p,sizeof(p)))return Status::InvalidOwnedInput;
    const auto tx=std::uint16_t(in.x16+in.bias16+std::int32_t(in.origin_x16)),ty=std::uint16_t(in.y16+in.bias16+std::int32_t(in.origin_y16));
    for(unsigned k=0;k<5;++k)for(unsigned i=0;i<g.groups[k].count;++i){
        const auto xy=g.groups[k].points[i];
        if(std::uint16_t(xy.x16-tx)>in.width16||std::uint16_t(xy.y16-ty)>in.height16)return Status::UnsupportedGeometry;
    }
    for(unsigned k=0;k<21;++k)for(unsigned i=0;i<18;++i){
        Color c;
        if(i<g.groups[k].count){
            if(k<5){const auto xy=g.groups[k].points[i];c=primary(p,in.width16,in.height16,std::uint16_t(xy.x16-tx),std::uint16_t(xy.y16-ty));}
            else {const auto index=k<17?(k-5)%3+i%2:i/2;c=p.border[index];c.c[3]=std::uint8_t(unsigned(c.c[3])*p.opacity/255);}
        }
        out.groups[k][i]=c;
    }
    return Status::Ok;
}
Result draw(const Geometry& g,const Colors& colors,const Context& ctx,const Target& target) noexcept {
    Result out;
    if(!range(target.data,target.bytes)||!target.width||!target.height||target.width>2048||target.height>2048||target.stride_bytes<std::uint64_t(target.width)*4)return out;
    const auto needed=std::uint64_t(target.height-1)*target.stride_bytes+std::uint64_t(target.width)*4;
    if(needed>target.bytes){out.status=network_pane::Status::BufferTooSmall;return out;}
    if(overlap(target.data,target.bytes,&g,sizeof(g))||overlap(target.data,target.bytes,&colors,sizeof(colors))||overlap(target.data,target.bytes,&ctx,sizeof(ctx))||overlap(target.data,target.bytes,&target,sizeof(target)))return out;
    if(!context(ctx)){out.status=network_pane::Status::UnsupportedContext;return out;}
    if(!topology(g)){out.status=network_pane::Status::UnsupportedGeometry;return out;}
    out.status=network_pane::Status::Ok;
    if(ctx.left>ctx.right||ctx.top>ctx.bottom||ctx.left>=target.width||ctx.top>=target.height)return out;
    for(unsigned k=0;k<21;++k){const auto& group=g.groups[k];
        for(unsigned i=2;i<group.count;++i){const unsigned a=group.primitive==5?0:i-2;
            triangle(group.points[a],group.points[i-1],group.points[i],colors.groups[k][a],colors.groups[k][i-1],colors.groups[k][i],ctx,target,out);
        }
    }
    return out;
}
}
