#include "raster.hpp"
#include <cstring>
#include <limits>

namespace eqoa::network_background_raster_v2 {
namespace {
bool range(const void* p,size_t n) noexcept {
    return p&&n&&n<=std::numeric_limits<uintptr_t>::max()-reinterpret_cast<uintptr_t>(p);
}
bool overlap(const void* a,size_t an,const void* b,size_t bn) noexcept {
    const uintptr_t x=reinterpret_cast<uintptr_t>(a),y=reinterpret_cast<uintptr_t>(b);
    return x<y+bn&&y<x+an;
}
int64_t floor_div(int64_t v,int64_t denominator) noexcept {
    const int64_t q=v/denominator,r=v%denominator;
    return q-(r<0);
}
uint8_t sat(int64_t v) noexcept {return uint8_t(v<0?0:v>255?255:v);}
int32_t bound(int64_t v,int32_t limit) noexcept {return v<0?0:v>limit?limit:int32_t(v);}
uint32_t minimum(uint32_t a,uint32_t b) noexcept {return a<b?a:b;}
uint32_t maximum(uint32_t a,uint32_t b) noexcept {return a>b?a:b;}
Status validate_source(const Source& source) noexcept {
    if(!range(source.data,source.bytes))return Status::InvalidOwnedInput;
    return source.bytes<SourceBytes?Status::BufferTooSmall:Status::Ok;
}
struct Footprint { int32_t x0=0,x1=0,y0=0,y1=0;uint32_t fx=0,fy=0; };
bool footprint(int32_t u,int32_t v,Footprint& out) noexcept {
    const int64_t sx=int64_t(u)-32768,sy=int64_t(v)-32768;
    const int64_t x=floor_div(sx,65536),y=floor_div(sy,65536);
    out.fx=uint32_t((sx-x*65536)/4096);out.fy=uint32_t((sy-y*65536)/4096);
    out.x0=bound(x,1023);out.x1=bound(x+1,1023);
    out.y0=bound(y,63);out.y1=bound(y+1,63);
    return out.x0<int32_t(Width)&&out.x1<int32_t(Width)&&
           out.y0<int32_t(StripHeight)&&out.y1<int32_t(StripHeight);
}
Color texel(const Source& source,uint32_t strip,int32_t x,int32_t y) noexcept {
    Color c;const size_t offset=(size_t(strip)*Width*StripHeight+size_t(y)*Width+uint32_t(x))*4;
    std::memcpy(c.c,source.data+offset,4);return c;
}
Color filtered(const Source& source,uint32_t strip,const Footprint& p) noexcept {
    const Color a=texel(source,strip,p.x0,p.y0),b=texel(source,strip,p.x1,p.y0);
    const Color c=texel(source,strip,p.x0,p.y1),d=texel(source,strip,p.x1,p.y1);
    Color out;
    for(unsigned k=0;k<4;++k) {
        const int64_t top=a.c[k]+floor_div((int64_t(b.c[k])-a.c[k])*p.fx,16);
        const int64_t bottom=c.c[k]+floor_div((int64_t(d.c[k])-c.c[k])*p.fx,16);
        out.c[k]=uint8_t(top+floor_div((bottom-top)*p.fy,16));
    }
    return out;
}
bool supported(const Context& c) noexcept {
    return c.origin_x16==0x6c00&&c.origin_y16==0x7200&&
        c.bitmap_origin_x16==c.origin_x16&&c.bitmap_origin_y16==c.origin_y16&&c.field_offset==0&&
        c.left<Width&&c.right<Width&&c.top<Height&&c.bottom<Height&&
        c.opacity<=255&&c.background_alpha==0&&c.frame_psm==0&&c.frame_mask==0&&
        c.colclamp==1&&c.dthe==0&&c.pabe==0&&c.fba==0&&c.primitive==0x15c&&
        c.texture0==0x20061405a802b000ULL&&c.texture1==0x1000000061ULL&&
        c.clamp==0x3fc003fc005ULL&&c.test==0xd&&c.alpha==0x8000000044ULL;
}
struct Rect {uint32_t left=0,top=0,right=0,bottom=0;}; // exclusive right/bottom
bool clipped(uint32_t strip,const Context& c,const Target& t,Rect& out) noexcept {
    // Both original positions for index8 are outside the original scissor.
    // Preserve that ninth draw's existence without inventing visible geometry.
    if(strip==StripCount||c.left>c.right||c.top>c.bottom)return false;
    out.left=c.left;out.top=maximum(c.top,strip*StripHeight);
    out.right=minimum(c.right+1,t.width);out.bottom=minimum(minimum(c.bottom+1,t.height),(strip+1)*StripHeight);
    return out.left<out.right&&out.top<out.bottom;
}
}
Sample sample(const Source& source,uint32_t strip,int32_t u,int32_t v) noexcept {
    Sample out;out.status=validate_source(source);if(out.status!=Status::Ok)return out;
    if(strip>=StripCount){out.status=Status::InvalidStrip;return out;}
    Footprint p;
    if(!footprint(u,v,p)){out.status=Status::UnresidentTextureTap;return out;}
    out.color=filtered(source,strip,p);return out;
}
Color shade(Color texture,Color current,Color destination) noexcept {
    Color source,out;
    for(unsigned k=0;k<4;++k)source.c[k]=sat(uint32_t(texture.c[k])*current.c[k]/128);
    if(source.c[3]==0)return destination; // TEST 0x0d: GREATER 0; AFAIL KEEP.
    for(unsigned k=0;k<3;++k)out.c[k]=sat(destination.c[k]+floor_div((int64_t(source.c[k])-destination.c[k])*source.c[3],128));
    out.c[3]=source.c[3];return out;
}
Result draw(const Source& source,const Context& context,const Target& target) noexcept {
    Result out;out.status=validate_source(source);if(out.status!=Status::Ok)return out;
    if(!range(target.data,target.bytes)||!target.width||!target.height||
       target.width>Width||target.height>Height||target.stride_bytes<uint64_t(target.width)*4) {
        out.status=Status::InvalidOwnedInput;return out;
    }
    const uint64_t required=uint64_t(target.height-1)*target.stride_bytes+uint64_t(target.width)*4;
    if(required>target.bytes){out.status=Status::BufferTooSmall;return out;}
    if(overlap(target.data,target.bytes,source.data,source.bytes)||
       overlap(target.data,target.bytes,&source,sizeof(source))||
       overlap(target.data,target.bytes,&context,sizeof(context))||
       overlap(target.data,target.bytes,&target,sizeof(target))) {
        out.status=Status::InvalidOwnedInput;return out;
    }
    if(!supported(context)){out.status=Status::UnsupportedContext;return out;}
    if(context.phase!=Phase::Constructed&&context.phase!=Phase::Updated){out.status=Status::UnsupportedPhase;return out;}
    // Monotone axis-aligned UVs: extrema bound every tap. This is a complete
    // preflight for the accepted integral1:1 geometry, not a mid-draw check.
    for(uint32_t strip=0;strip<=StripCount;++strip) {
        Rect r;if(!clipped(strip,context,target,r))continue;
        Footprint first,last;
        if(!footprint(int32_t(r.left*65536),int32_t((r.top-strip*StripHeight)*65536),first)||
           !footprint(int32_t((r.right-1)*65536),int32_t((r.bottom-1-strip*StripHeight)*65536),last)) {
            out.status=Status::UnresidentTextureTap;return out;
        }
    }
    const Color current{{64,64,64,uint8_t(128*context.opacity/255)}};
    out.status=Status::Ok;
    for(uint32_t strip=0;strip<=StripCount;++strip) {
        ++out.strips_considered;out.triangles+=2;Rect r;
        if(!clipped(strip,context,target,r)){++out.clipped_strips;continue;}
        for(uint32_t y=r.top;y<r.bottom;++y)for(uint32_t x=r.left;x<r.right;++x) {
            Footprint p;footprint(int32_t(x*65536),int32_t((y-strip*StripHeight)*65536),p);
            uint8_t* pixel=target.data+size_t(y)*target.stride_bytes+size_t(x)*4;
            const Color texture=filtered(source,strip,p);
            if(uint32_t(texture.c[3])*current.c[3]/128==0)continue; // Failed alpha test: no destination write.
            Color old;std::memcpy(old.c,pixel,4);const Color color=shade(texture,current,old);
            std::memcpy(pixel,color.c,4);++out.pixels_written;
        }
    }
    return out;
}
}
