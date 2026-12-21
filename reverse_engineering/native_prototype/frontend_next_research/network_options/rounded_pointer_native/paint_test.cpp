#include "paint.hpp"
#include <array>
#include <cassert>
#include <cstring>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
using namespace eqoa::network_pointer;
namespace {
unsigned checks=0;
void check(bool value){++checks;if(!value)std::abort();}
void save(const char* name,const void* data,std::size_t n){std::ofstream f(name,std::ios::binary);f.write(static_cast<const char*>(data),std::streamsize(n));check(bool(f));}
void background(std::vector<std::uint8_t>& b){std::fill(b.begin(),b.end(),109);for(unsigned y=0;y<100;++y)for(unsigned x=0;x<400;++x){auto* p=b.data()+y*1616+x*4;p[0]=std::uint8_t(x*3+y);p[1]=std::uint8_t(x+y*2);p[2]=std::uint8_t(x*7+y*5);p[3]=77;}}
}
int main(int argc,char** argv){
    if(argc>1&&std::string(argv[1])=="paint"){
        unsigned n;std::cin>>n;
        for(unsigned row=0;row<n;++row){
            Input in;Palette p;unsigned v;std::cin>>in.width16>>in.height16>>in.bank>>p.opacity;
            for(auto* bank:{p.primary,p.border})for(unsigned c=0;c<4;++c)for(auto& b:bank[c].c){std::cin>>v;b=std::uint8_t(v);}
            // Translation wraps are deliberately exercised without changing
            // original local gradient coordinates.
            in.x16=65535;in.y16=-65535;in.bias16=65535;in.origin_x16=65535;in.origin_y16=0;
            Geometry g;Colors colors;check(generate(in,g)==Status::Ok);auto status=paint(in,g,p,colors);std::cout<<unsigned(status);
            for(const auto& bank:colors.groups)for(auto c:bank)for(auto b:c.c)std::cout<<' '<<unsigned(b);
            std::cout<<'\n';
        }
        return 0;
    }
    Input in;in.x16=40*16+3;in.y16=30*16+7;in.width16=5120;in.height16=448;
    Geometry g;Colors colors;Palette p;Context ctx;check(generate(in,g)==Status::Ok);check(paint(in,g,p,colors)==Status::Ok);
    std::vector<std::uint8_t> bytes(100*1616),old;Target t{bytes.data(),bytes.size(),400,100,1616};
    background(bytes);auto full=draw(g,colors,ctx,t);check(full.status==eqoa::network_pane::Status::Ok&&full.triangles==268&&full.pixels_written>0);save("rounded_canvas.rgba",bytes.data(),bytes.size());
    background(bytes);ctx.left=61;ctx.top=32;ctx.right=301;ctx.bottom=73;auto clipped=draw(g,colors,ctx,t);check(clipped.status==eqoa::network_pane::Status::Ok&&clipped.pixels_written<full.pixels_written);save("rounded_scissor.rgba",bytes.data(),bytes.size());
    background(bytes);old=bytes;p.opacity=0;check(paint(in,g,p,colors)==Status::Ok);auto transparent=draw(g,colors,ctx,t);check(transparent.pixels_written==0&&bytes==old);
    p.opacity=255;check(paint(in,g,p,colors)==Status::Ok);
    // Validation is atomic: unsupported state never changes destination.
    auto invalid=ctx;invalid.test=0;check(draw(g,colors,invalid,t).status==eqoa::network_pane::Status::UnsupportedContext&&bytes==old);
    auto small=t;small.bytes=100;check(draw(g,colors,ctx,small).status==eqoa::network_pane::Status::BufferTooSmall&&bytes==old);
    small=t;small.stride_bytes=1599;check(draw(g,colors,ctx,small).status==eqoa::network_pane::Status::InvalidOwnedInput&&bytes==old);
    auto invalid_g=g;invalid_g.groups[20].count=19;check(draw(invalid_g,colors,ctx,t).status==eqoa::network_pane::Status::UnsupportedGeometry&&bytes==old);
    auto empty=ctx;empty.left=399;empty.right=0;check(draw(g,colors,empty,t).pixels_written==0&&bytes==old);
    Target aliases{reinterpret_cast<std::uint8_t*>(&g),sizeof(g),1,1,4};check(draw(g,colors,ctx,aliases).status==eqoa::network_pane::Status::InvalidOwnedInput);
    aliases={reinterpret_cast<std::uint8_t*>(&colors),sizeof(colors),1,1,4};check(draw(g,colors,ctx,aliases).status==eqoa::network_pane::Status::InvalidOwnedInput);
    Colors kept=colors;p.mode=1;check(paint(in,g,p,colors)==Status::UnsupportedGeometry&&!std::memcmp(&colors,&kept,sizeof(colors)));p.mode=0;p.opacity=256;check(paint(in,g,p,colors)==Status::UnsupportedGeometry&&!std::memcmp(&colors,&kept,sizeof(colors)));p.opacity=255;
    invalid_g=g;invalid_g.groups[0].points[0].x16=0;check(paint(in,invalid_g,p,colors)==Status::UnsupportedGeometry&&!std::memcmp(&colors,&kept,sizeof(colors)));
    invalid_g=g;invalid_g.groups[0].primitive=4;check(paint(in,invalid_g,p,colors)==Status::UnsupportedGeometry&&!std::memcmp(&colors,&kept,sizeof(colors)));
    // Single shared edge with alpha1 must not blend twice, and alpha0 must
    // preserve destination alpha as well as RGB. Source topology is retained;
    // only the center's first triangles are nondegenerate in this fixture.
    Geometry seam=g;Colors seam_colors{};
    for(auto& group:seam.groups)for(auto& point:group.points)point={0x6c00,0x7200};
    auto& fan=seam.groups[0];fan.points[0]={0x6c00,0x7200};fan.points[1]={0x6d00,0x7200};fan.points[2]={0x6d00,0x7300};fan.points[3]={0x6c00,0x7300};
    for(auto& c:seam_colors.groups[0])c={{255,0,0,1}};
    std::array<std::uint8_t,16*16*4> square{};Target st{square.data(),square.size(),16,16,64};Context sc;
    const auto sr=draw(seam,seam_colors,sc,st);check(sr.pixels_written==256);
    for(unsigned pixel=0;pixel<256;++pixel)check(square[pixel*4]==1&&square[pixel*4+3]==1);
    for(auto& c:seam_colors.groups[0])c.c[3]=0;
    auto before=square;check(draw(seam,seam_colors,sc,st).pixels_written==0&&square==before);
    fan.points[3]=fan.points[0];
    for(auto& c:seam_colors.groups[0])c={{200,100,50,64}};
    for(unsigned i=0;i<256;++i){square[i*4]=20;square[i*4+1]=60;square[i*4+2]=100;square[i*4+3]=77;}
    before=square;auto single=draw(seam,seam_colors,sc,st);check(single.pixels_written>0&&single.pixels_written<256);
    const unsigned inside=(5*16+10)*4;check(square[inside]==110&&square[inside+1]==80&&square[inside+2]==75&&square[inside+3]==64);
    const auto once=square;square=before;std::swap(fan.points[1],fan.points[2]);
    auto reverse=draw(seam,seam_colors,sc,st);check(reverse.pixels_written==single.pixels_written&&square==once);
    std::cout<<"{\"status\":\"passed\",\"checks\":"<<checks<<",\"full_writes\":"<<full.pixels_written<<",\"scissor_writes\":"<<clipped.pixels_written<<"}\n";
}
