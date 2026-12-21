#include "pointer.hpp"
#include "sample_words.hpp"
#include <cstddef>

namespace eqoa::network_pointer {
namespace {
bool overlap(const void* a,std::size_t an,const void* b,std::size_t bn) noexcept {
    const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);
    return x<y+bn&&y<x+an;
}
std::int32_t product(std::int32_t radius,std::uint32_t word) noexcept {
    const auto exponent=(word>>23)&255;
    if(!exponent)return 0;
    const auto magnitude=std::uint64_t(radius<0?-radius:radius)*((word&0x7fffff)|0x800000);
    const auto value=std::int32_t(magnitude>>(150-exponent));
    return (radius<0)!=bool(word>>31)?-value:value;
}
void point(Group& group,unsigned index,std::int32_t x,std::int32_t y,const Input& in) noexcept {
    group.points[index]={std::uint16_t(x+in.x16+in.bias16+std::int32_t(in.origin_x16)),
                         std::uint16_t(y+in.y16+in.bias16+std::int32_t(in.origin_y16))};
}
void setup(Group& group,std::uint32_t offset,unsigned primitive,unsigned count) noexcept {
    group.source_offset=offset;group.primitive=primitive;group.count=count;
    for(auto& p:group.points)p={};
}
}
Status generate(const Input& in,Geometry& out) noexcept {
    if(overlap(&in,sizeof(in),&out,sizeof(out)))return Status::InvalidOwnedInput;
    if(in.width16<0||in.height16<0||in.width16>32767||in.height16>32767||
       in.x16< -65535||in.x16>65535||in.y16< -65535||in.y16>65535||in.bias16< -65535||in.bias16>65535||
       in.origin_x16>65535||in.origin_y16>65535||in.bank>1)return Status::UnsupportedGeometry;
    const auto w=in.width16,h=in.height16;
    const auto lx=w<512?w/4:128,ly=h<512?h/4:128;
    const auto cx=w>>1,cy=h>>1,hx=(w-4*lx)>>1,hy=(h-4*ly)>>1;
    const auto xr=cx+hx,xl=cx-hx,yt=cy-hy,yb=cy+hy;
    const std::int32_t center[14][2]={{cx,cy},{xr,yt-ly},{xr,yt},{xr+lx,yt},{xr+lx,yb},{xr,yb},
        {xr,yb+ly},{xl,yb+ly},{xl,yb},{xl-lx,yb},{xl-lx,yt},{xl,yt},{xl,yt-ly},{xr,yt-ly}};
    setup(out.groups[0],0x990+in.bank*0x8c0,5,14);
    for(unsigned i=0;i<14;++i)point(out.groups[0],i,center[i][0],center[i][1],in);
    for(unsigned corner=0;corner<4;++corner){
        const auto px=(corner&1)?w-2*lx:2*lx,py=(corner&2)?h-2*ly:2*ly;
        auto& inner=out.groups[1+corner];setup(inner,0xb70+corner*0x1a0+in.bank*0x8c0,5,12);
        for(unsigned i=0;i<4;++i)point(inner,i,px,py,in);
        for(unsigned i=0;i<8;++i){const auto* a=sample_words[corner*8+i];
            point(inner,4+i,px+product(lx,a[0]),py+product(ly,a[1]),in);
        }
        for(unsigned band=0;band<3;++band){
            const auto r0=band==0?-88:band==1?0:176,r1=band==0?0:band==1?176:264;
            auto& group=out.groups[5+corner*3+band];setup(group,0x1ad0+corner*0xe80+band*0x260+in.bank*0x740,4,18);
            for(unsigned i=0;i<8;++i){const auto* a=sample_words[corner*8+i];
                point(group,i*2,px+product(lx+r0,a[0]),py+product(ly+r0,a[1]),in);
                point(group,i*2+1,px+product(lx+r1,a[0]),py+product(ly+r1,a[1]),in);
            }
            group.points[16]=group.points[15];group.points[17]=group.points[15];
        }
    }
    for(unsigned side=0;side<4;++side){
        const auto px=side==0?w-2*lx:side==1?2*lx:side==2?lx:w-lx;
        const auto py=side==0?ly:side==1?h-ly:side==2?2*ly:h-2*ly;
        const auto length=side<2?w-4*lx:h-4*ly;
        auto& group=out.groups[17+side];setup(group,0x54d0+side*0x280+in.bank*0x140,4,8);
        for(unsigned i=0;i<4;++i){const auto radial=i==0?-88:i==1?0:i==2?176:264;
            if(side==0){point(group,i*2,px,py-radial,in);point(group,i*2+1,px-length,py-radial,in);}
            else if(side==1){point(group,i*2,px,py+radial,in);point(group,i*2+1,px+length,py+radial,in);}
            else if(side==2){point(group,i*2,px-radial,py,in);point(group,i*2+1,px-radial,py+length,in);}
            else{point(group,i*2,px+radial,py,in);point(group,i*2+1,px+radial,py-length,in);}
        }
    }
    return Status::Ok;
}
}
