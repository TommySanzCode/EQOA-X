#include "pointer.hpp"
#include <array>
#include <cstring>
#include <cstdlib>
#include <iostream>
#include <string>
using namespace eqoa::network_pointer;
static unsigned checks=0;
static void check(bool pass){++checks;if(!pass){std::cerr<<"check "<<checks<<" failed\n";std::abort();}}
int main(int argc,char** argv){
    if(argc==2&&std::string(argv[1])=="generate"){
        unsigned count;std::cin>>count;
        for(unsigned i=0;i<count;++i){Input in;std::cin>>in.x16>>in.y16>>in.width16>>in.height16>>in.bias16>>in.origin_x16>>in.origin_y16>>in.bank;
            Geometry out;std::cout<<unsigned(generate(in,out));
            for(const auto& group:out.groups){std::cout<<' '<<group.source_offset<<' '<<group.primitive<<' '<<group.count;
                for(const auto& p:group.points)std::cout<<' '<<p.x16<<' '<<p.y16;
            }
            std::cout<<'\n';
        }
        return std::cin?0:2;
    }
    struct Guarded { std::array<std::uint8_t,32> before;Geometry geometry;std::array<std::uint8_t,32> after; };
    Guarded out{};out.before.fill(0x37);out.after.fill(0xe9);
    Input in;in.width16=5632;in.height16=640;
    check(generate(in,out.geometry)==Status::Ok);unsigned vertices=0;
    for(unsigned i=0;i<21;++i){const auto& g=out.geometry.groups[i];vertices+=g.count;
        check(g.count==(i==0?14:i<5?12:i<17?18:8));check(g.primitive==(i<5?5:4));
        for(unsigned j=g.count;j<18;++j)check(!g.points[j].x16&&!g.points[j].y16);
    }
    check(vertices==310);
    for(unsigned i=0;i<32;++i)check(out.before[i]==0x37&&out.after[i]==0xe9);
    const auto before=out;
    for(unsigned field=0;field<12;++field){auto bad=in;
        switch(field){case 0:bad.width16=-1;break;case 1:bad.height16=-1;break;case 2:bad.width16=32768;break;
            case 3:bad.height16=32768;break;case 4:bad.x16=-65536;break;case 5:bad.x16=65536;break;
            case 6:bad.y16=-65536;break;case 7:bad.y16=65536;break;case 8:bad.bias16=-65536;break;
            case 9:bad.origin_x16=65536;break;case 10:bad.origin_y16=65536;break;default:bad.bank=2;break;}
        check(generate(bad,out.geometry)==Status::UnsupportedGeometry);check(!std::memcmp(&before,&out,sizeof out));
    }
    union Shared { Input input;Geometry geometry;Shared():input{}{} } shared;
    check(generate(shared.input,shared.geometry)==Status::InvalidOwnedInput);
    // Packed wrap and maximum dimensions are also compared with original words.
    in={65535,-65535,32767,32767,65535,65535,0,1};check(generate(in,out.geometry)==Status::Ok);
    for(unsigned i=0;i<32;++i)check(out.before[i]==0x37&&out.after[i]==0xe9);
    std::cout<<"{\"status\":\"passed\",\"checks\":"<<checks<<"}\n";
}
