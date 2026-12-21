#include "queue.hpp"
#include <cassert>
#include <cstdio>
using namespace eqoa::ntgui_draw_queue;
namespace {
struct Work {Word image[32]{},global=0x60000;Region regions[2]={{0x60000,reinterpret_cast<std::uint8_t*>(image),sizeof image},{0x10e4778,reinterpret_cast<std::uint8_t*>(&global),4}};World world{regions,2};State state;Observation observation{0xaaaa,0xbbbb};Work(){image[0]=0x60020;image[1]=0x60020;image[2]=4;}};
}
int main(){unsigned checks=0;
 {Work w;assert(run(w.state,w.world,0x171828,0xf40000d0,w.observation)==Status::Ok);++checks;assert(w.observation.remaining==64&&w.observation.appended==1);++checks;assert(w.image[1]==0x60030&&w.image[8]==0x50000000&&w.image[9]==0x40000d0&&w.image[12]==0x70000000);++checks;}
 {Work w;w.image[2]=0;assert(run(w.state,w.world,0x171828,0x40000d0,w.observation)==Status::Ok&&w.observation.appended==0&&w.image[8]==0);++checks;}
 {Work w;assert(run(w.state,w.world,0x171828,0,w.observation)==Status::Ok&&w.observation.remaining==64&&!w.observation.appended&&w.image[1]==0x60020);++checks;}
 {Work w;w.regions[1].address=0x10e477c;assert(run(w.state,w.world,0x171828,1,w.observation)==Status::UnmappedField&&w.state.failed_at==0x10e4778);++checks;assert(w.observation.remaining==0xaaaa&&w.observation.appended==0xbbbb);++checks;assert(run(w.state,w.world,0x178a68,w.global,w.observation)==Status::UnmappedField&&w.state.failed_at==0x10e4778);++checks;}
 {Work w;w.regions[0].bytes=0x2c;assert(run(w.state,w.world,0x171828,1,w.observation)==Status::UnmappedField&&w.state.failed_at==0x6002c);++checks;assert(w.image[8]==0&&w.image[1]==0x60020&&w.observation.appended==0xbbbb);++checks;}
 {Work w;w.regions[0].bytes=0x34;assert(run(w.state,w.world,0x171828,1,w.observation)==Status::UnmappedField&&w.state.failed_at==0x6003c);++checks;assert(w.image[8]==0x50000000&&w.image[9]==1&&w.image[1]==0x60030&&w.observation.appended==0xbbbb);++checks;}
 {Work w;w.regions[1].data=w.regions[0].data;assert(run(w.state,w.world,0x171828,1,w.observation)==Status::InvalidOwnership&&w.observation.appended==0xbbbb);++checks;}
 {Work w;w.image[1]=0x60021;assert(run(w.state,w.world,0x171828,1,w.observation)==Status::UnmappedField&&w.state.failed_at==0x6002d);++checks;}
 {Work w;assert(run(w.state,w.world,0x1234,1,w.observation)==Status::UnknownEntry&&w.state.failed_at==0x1234&&w.observation.appended==0xbbbb);++checks;}
 std::printf("%u queue boundary assertions passed\n",checks);
}
