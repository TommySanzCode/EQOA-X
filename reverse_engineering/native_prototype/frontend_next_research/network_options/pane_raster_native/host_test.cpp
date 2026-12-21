#include "pane.hpp"
#include <array>
#include <cassert>
#include <cstring>
#include <fstream>
#include <iostream>
#include <string>
using namespace eqoa::network_pane;
static unsigned checks=0;
static void check(bool v){++checks;if(!v){std::cerr<<"check "<<checks<<" failed\n";std::abort();}}
static void save(const char* name,const void* p,std::size_t n){std::ofstream f(name,std::ios::binary);f.write(static_cast<const char*>(p),std::streamsize(n));check(bool(f));}
static Color rgba(unsigned r,unsigned g,unsigned b,unsigned a){return Color{{std::uint8_t(r),std::uint8_t(g),std::uint8_t(b),std::uint8_t(a)}};}
int main(int argc,char** argv){
    if(argc==2&&std::string(argv[1])=="generate"){
        unsigned count;std::cin>>count;
        for(unsigned n=0;n<count;++n){
            Input in;std::cin>>in.x16>>in.y16>>in.width16>>in.height16>>in.bias16>>in.origin_x16>>in.origin_y16>>in.opacity;
            for(auto& col:in.corners)for(auto& b:col.c){unsigned v;std::cin>>v;b=std::uint8_t(v);}
            Fan out;const auto status=generate(in,out);std::cout<<unsigned(status);
            for(const auto& v:out.vertex){std::cout<<' '<<v.x16<<' '<<v.y16;for(auto b:v.color.c)std::cout<<' '<<unsigned(b);}
            std::cout<<'\n';
        }
        return std::cin?0:2;
    }
    constexpr unsigned width=80,height=64,stride=width*4+16;
    std::array<std::uint8_t,32+height*stride+32> pixels;pixels.fill(0x6d);
    Target target{pixels.data()+32,height*stride,width,height,stride};Context ctx;ctx.right=width-1;ctx.bottom=height-1;
    Input in;in.x16=8*16;in.y16=7*16;in.width16=32*16;in.height16=20*16;
    for(auto& c:in.corners)c=rgba(190,50,120,64);
    Fan fan;check(generate(in,fan)==Status::Ok);
    auto result=draw(fan,ctx,target);check(result.status==Status::Ok&&result.pixels_written==640&&result.triangles==12&&result.degenerate_triangles==8);
    const auto expected=blend(in.corners[0],rgba(109,109,109,109));
    for(unsigned y=0;y<height;++y)for(unsigned x=0;x<width;++x){
        const bool inside=x>=8&&x<40&&y>=7&&y<27;auto* p=target.data+y*stride+x*4;
        check(inside?std::memcmp(p,expected.c,4)==0:p[0]==109&&p[1]==109&&p[2]==109&&p[3]==109);
    }
    for(unsigned y=0;y<height;++y)for(unsigned x=width*4;x<stride;++x)check(target.data[y*stride+x]==0x6d);
    for(unsigned i=0;i<32;++i)check(pixels[i]==0x6d&&pixels[pixels.size()-1-i]==0x6d);
    save("constant_canvas.rgba",target.data,target.bytes);
    pixels.fill(0x6d);ctx.left=13;ctx.top=11;ctx.right=19;ctx.bottom=18;
    result=draw(fan,ctx,target);check(result.status==Status::Ok&&result.pixels_written==56);
    for(unsigned y=0;y<height;++y)for(unsigned x=0;x<width;++x){const bool inside=x>=13&&x<=19&&y>=11&&y<=18;const auto* p=target.data+y*stride+x*4;check(inside?std::memcmp(p,expected.c,4)==0:p[0]==109&&p[3]==109);}
    save("scissor_canvas.rgba",target.data,target.bytes);
    // TEST0x0d is GREATER0/KEEP: transparent fragments write neither RGB nor A.
    for(auto& c:in.corners)c.c[3]=0;
    check(generate(in,fan)==Status::Ok);pixels.fill(0x6d);const auto transparent_before=pixels;
    result=draw(fan,ctx,target);check(result.status==Status::Ok&&result.pixels_written==0);
    check(pixels==transparent_before);
    // The nearest passing value is one, including its source alpha write.
    for(auto& c:in.corners)c.c[3]=1;
    check(generate(in,fan)==Status::Ok);result=draw(fan,ctx,target);
    check(result.status==Status::Ok&&result.pixels_written==56);
    const auto low_alpha=blend(in.corners[0],rgba(109,109,109,109));
    check(std::memcmp(target.data+11*stride+13*4,low_alpha.c,4)==0);
    // Original opacity narrowing can reduce alpha one back to zero.
    in.opacity=1;check(generate(in,fan)==Status::Ok);pixels.fill(0x6d);
    result=draw(fan,ctx,target);check(result.pixels_written==0&&pixels==transparent_before);
    in.opacity=255;
    // Reject after Gouraud interpolation: the left half rounds alpha to zero,
    // while the right half reaches one. Shared fan edges must not double-write.
    in.corners[0].c[3]=0;in.corners[1].c[3]=2;in.corners[2].c[3]=0;in.corners[3].c[3]=2;
    ctx.left=0;ctx.top=0;ctx.right=width-1;ctx.bottom=height-1;
    check(generate(in,fan)==Status::Ok);pixels.fill(0x6d);result=draw(fan,ctx,target);
    check(result.status==Status::Ok&&result.pixels_written==320);
    for(unsigned y=0;y<height;++y)for(unsigned x=0;x<width;++x){
        const bool passes=x>=24&&x<40&&y>=7&&y<27;
        const auto* p=target.data+y*stride+x*4;
        check(passes?std::memcmp(p,low_alpha.c,4)==0:p[0]==109&&p[1]==109&&p[2]==109&&p[3]==109);
    }
    save("alpha_ramp_canvas.rgba",target.data,target.bytes);
    // Nonzero source corners at opacity zero must leave the whole allocation.
    for(auto& c:in.corners)c.c[3]=255;
    in.opacity=0;check(generate(in,fan)==Status::Ok);pixels.fill(0x6d);result=draw(fan,ctx,target);
    check(result.pixels_written==0&&pixels==transparent_before);
    in.opacity=255;
    // Every invalid-input return preserves the target.
    auto before=pixels;auto invalid_ctx=ctx;invalid_ctx.frame_psm=2;
    check(draw(fan,invalid_ctx,target).status==Status::UnsupportedContext&&pixels==before);
    auto short_target=target;short_target.bytes=10;check(draw(fan,ctx,short_target).status==Status::BufferTooSmall&&pixels==before);
    auto invalid_target=target;invalid_target.data=nullptr;check(draw(fan,ctx,invalid_target).status==Status::InvalidOwnedInput&&pixels==before);
    invalid_target=target;invalid_target.stride_bytes=1;check(draw(fan,ctx,invalid_target).status==Status::InvalidOwnedInput&&pixels==before);
    auto invalid_fan=fan;invalid_fan.vertex[13].x16++;check(draw(invalid_fan,ctx,target).status==Status::UnsupportedGeometry&&pixels==before);
    Target alias{reinterpret_cast<std::uint8_t*>(&fan),sizeof fan,1,1,4};const auto fan_before=fan;
    check(draw(fan,ctx,alias).status==Status::InvalidOwnedInput&&!std::memcmp(&fan,&fan_before,sizeof fan));
    for(unsigned field=0;field<9;++field){auto bad=in;if(field<4)bad.margins16[field]=1;else if(field<8)bad.corner_shape[field-4]=1;else bad.edge_width16=1;
        const auto old=fan;check(generate(bad,fan)==Status::UnsupportedPane&&!std::memcmp(&old,&fan,sizeof fan));}
    auto bad=in;bad.width16=-1;check(generate(bad,fan)==Status::UnsupportedPane);bad=in;bad.width16=32768;check(generate(bad,fan)==Status::UnsupportedPane);bad=in;bad.opacity=256;check(generate(bad,fan)==Status::UnsupportedPane);
    // Signed blend saturation and source alpha above128 are intentionally kept.
    check(blend(rgba(0,255,128,255),rgba(255,0,64,1)).c[0]==0);
    check(blend(rgba(0,255,128,255),rgba(255,0,64,1)).c[1]==255);
    check(blend(rgba(0,255,128,1),rgba(255,0,64,1)).c[0]==253);
    Input gradient;gradient.x16=13*16+7;gradient.y16=4*16+3;gradient.width16=37*16+1;gradient.height16=29*16+5;gradient.opacity=192;
    gradient.corners[0]=rgba(16,48,112,33);gradient.corners[1]=rgba(255,90,15,192);gradient.corners[2]=rgba(23,211,54,250);gradient.corners[3]=rgba(170,13,220,97);
    check(generate(gradient,fan)==Status::Ok);pixels.fill(0x6d);
    for(unsigned y=0;y<height;++y)for(unsigned x=0;x<width;++x){auto* p=target.data+y*stride+x*4;p[0]=std::uint8_t(x*3+y);p[1]=std::uint8_t(x+y*2);p[2]=std::uint8_t(x*7+y*5);p[3]=77;}
    ctx.left=8;ctx.top=6;ctx.right=68;ctx.bottom=47;
    result=draw(fan,ctx,target);check(result.status==Status::Ok&&result.pixels_written==1036);
    static_assert(sizeof(Fan)==112,"fixture wire layout");save("gradient_fan.bin",&fan,sizeof fan);save("gradient_canvas.rgba",target.data,target.bytes);
    std::cout<<"{\"status\":\"passed\",\"checks\":"<<checks<<"}\n";
}
