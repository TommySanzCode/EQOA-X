#include "render.hpp"
#include <cassert>
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_packet_fan_render;
namespace {
struct Work {
 alignas(16)std::uint8_t packet[512],pixels[256];alignas(16)Word tags[2049*4]{};
 State state;Region regions[2]={{0x60000,packet,sizeof packet},{0x70000,reinterpret_cast<std::uint8_t*>(tags),sizeof tags}};World world{regions,2};Target target{pixels,sizeof pixels,8,8,32};
 Work(const std::uint8_t*data){std::memcpy(packet,data,512);std::memset(pixels,0x33,sizeof pixels);tags[0]=0x50000000;tags[1]=0x60000;tags[4]=0x70000000;}
 bool intact()const{for(auto v:pixels)if(v!=0x33)return false;return true;}
};
}
int main(int argc,char**argv){assert(argc==2);std::uint8_t packet[512];auto*f=std::fopen(argv[1],"rb");assert(f&&std::fread(packet,1,512,f)==512);std::fclose(f);unsigned checks=0;
 {Work w(packet);assert(consume(w.state,w.world,0x70000,w.target)==Status::Ok&&w.state.calls==1&&w.state.pixels==64);++checks;}
 {Work w(packet);w.tags[0]=0x70000000;w.tags[1]=0;assert(consume(w.state,w.world,0x70000,w.target)==Status::Ok&&w.state.calls==0&&w.intact());++checks;}
 {Work w(packet);w.target.bytes=255;assert(consume(w.state,w.world,0x70000,w.target)==Status::InvalidTarget&&w.intact());++checks;}
 {Work w(packet);w.target.data=w.packet;assert(consume(w.state,w.world,0x70000,w.target)==Status::InvalidOwnership&&w.state.status==Status::Ok);++checks;assert(!std::memcmp(packet,w.packet,512));++checks;}
 {Work w(packet);w.regions[1].address=0x60000;assert(consume(w.state,w.world,0x70000,w.target)==Status::InvalidOwnership&&w.intact());++checks;}
 {Work w(packet);w.regions[1].data=w.regions[0].data;assert(consume(w.state,w.world,0x70000,w.target)==Status::InvalidOwnership&&w.intact());++checks;}
 {Work w(packet);w.state.context.pabe=1;assert(consume(w.state,w.world,0x70000,w.target)==Status::UnsupportedContext&&w.intact()&&w.state.calls==0);++checks;}
 {Work w(packet);w.packet[0x1e8]=0x77;assert(consume(w.state,w.world,0x70000,w.target)==Status::UnsupportedRegister&&w.intact());++checks;assert(w.state.calls==0&&w.state.registers==0&&w.state.primitive==0);++checks;const auto at=w.state.failed_at;assert(consume(w.state,w.world,0x70000,w.target)==Status::UnsupportedRegister&&w.state.failed_at==at);++checks;}
 {Work w(packet);w.tags[1]=0x60004;assert(consume(w.state,w.world,0x70000,w.target)==Status::UnsupportedDMA&&w.intact());++checks;}
 {Work w(packet);w.regions[0].bytes=128;assert(consume(w.state,w.world,0x70000,w.target)==Status::UnmappedPacket&&w.intact());++checks;}
 {Work w(packet);for(unsigned i=0;i<2048;++i){w.tags[i*4]=0x50000000;w.tags[i*4+1]=0x60000;}w.tags[2048*4]=0x70000000;assert(consume(w.state,w.world,0x70000,w.target)==Status::TraversalLimit&&w.intact()&&w.state.calls==0);++checks;}
 std::printf("%u render boundary assertions passed\n",checks);
}
