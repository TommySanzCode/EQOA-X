#include "mesh.hpp"
#include "../core_resources_native/resources.hpp"
#include <cstdio>
#include <cstring>
#include <initializer_list>
using namespace eqoa::ntgui_pane_mesh;
namespace {unsigned checks=0;
#define CHECK(x) do{++checks;if(!(x)){std::printf("failed %d %s\n",__LINE__,#x);return 1;}}while(0)
struct Work {alignas(16)std::uint8_t image[0x5f00]{};Word table[16385]{};State state;Resources resources;Work(){Word guard=0;eqoa_core_resources::initialize(guard,table,16385);resources={table,16385};Word w=320;std::memcpy(image+0x5ac,&w,4);std::memcpy(image+0x5b0,&w,4);std::memset(image+0x5c0,0x7f,16);for(unsigned i=0;i<4;++i){w=1;std::memcpy(image+0x5ec0+i*4,&w,4);}}};
void put(Work&w,Word at,Word v){std::memcpy(w.image+at,&v,4);}Status run(Work&w,Word e){return eqoa::ntgui_pane_mesh::run(w.state,w.resources,e,{0x2100000,w.image,sizeof w.image});}
}
int main(){
 {Work w;CHECK(run(w,0x167e6c)==Status::Ok);CHECK(w.state.color_writes==14+36+54+8&&w.state.copied_bytes==4*3*8+54*3*8+8*3*8);}
 {Work w;w.resources={};CHECK(run(w,0x169d18)==Status::MissingAngleTable&&w.state.failed_at==0x14c6c4);CHECK(w.state.color_writes==1&&w.state.copied_bytes==24);CHECK(w.image[0xb60]==0x7f&&w.image[0xb80]==0x7f&&w.image[0xbe0]==0);CHECK(run(w,0x169950)==Status::MissingAngleTable&&w.state.failed_at==0x14c6c4);}
 {Work w;w.resources={};for(unsigned i=0;i<4;++i)put(w,0x5ec0+i*4,0);CHECK(run(w,0x167e6c)==Status::Ok);CHECK(run(w,0x169950)==Status::Ok);}
 {Work w;put(w,0x5e90,1);CHECK(run(w,0x167e6c)==Status::UnsupportedMode&&w.state.failed_at==0x16862c);CHECK(w.state.color_writes==14+36&&w.image[0x1ac0]==0&&w.image[0x54c0]==0);}
 {Work w;put(w,0x5ec0,2);CHECK(run(w,0x169950)==Status::UnsupportedShape&&w.state.failed_at==0x16afa0);CHECK(w.state.coordinate_writes==14);}
 {Work w;put(w,0x5ec0,3);CHECK(run(w,0x16b420)==Status::UnsupportedShape&&w.state.failed_at==0x16c4d8&&w.state.coordinate_writes==0);}
 {Work w;w.table[16384]=0x7fc00000;CHECK(run(w,0x169d18)==Status::UnsupportedAngleValue&&w.state.failed_at==0x14c6c4&&w.state.color_writes==1);}
 for(Word off:{Word(0x5ac),Word(0x5b0),Word(0x5eb0),Word(0x5ed0)}){Work w;put(w,off,0x80000000);std::uint8_t before[0x5f00];std::memcpy(before,w.image,sizeof before);CHECK(run(w,0x169950)==Status::UnsupportedDomain);CHECK(!std::memcmp(before,w.image,sizeof before)&&w.state.coordinate_writes==0&&w.state.copied_bytes==0);}
 {Work w;put(w,0x4ec,2);CHECK(run(w,0x167ecc)==Status::UnsupportedBank&&w.state.failed_at==0x167ecc);}
 {Work w;CHECK(run(w,0xabcdef)==Status::UnknownEntry&&w.state.failed_at==0xabcdef);}
 {Work w;CHECK(eqoa::ntgui_pane_mesh::run(w.state,w.resources,0x167ecc,{0,w.image,sizeof w.image})==Status::InvalidOwnership);CHECK(eqoa::ntgui_pane_mesh::run(w.state,w.resources,0x167ecc,{0x2100000,w.image,0x5eff})==Status::InvalidOwnership);w.resources.words=16386;CHECK(run(w,0x167ecc)==Status::InvalidOwnership&&w.state.status==Status::Ok);}
 {Work w;w.resources={reinterpret_cast<Word*>(w.image),16385};CHECK(run(w,0x167ecc)==Status::InvalidOwnership&&w.state.status==Status::Ok);}
 {Work w;w.resources={nullptr,1};CHECK(run(w,0x167ecc)==Status::InvalidOwnership&&w.state.status==Status::Ok);}
 {Work w;CHECK(eqoa::ntgui_pane_mesh::run(w.state,w.resources,0x167ecc,{0x2100000,reinterpret_cast<std::uint8_t*>(&w.state),sizeof w.image})==Status::InvalidOwnership);}
 std::printf("{\"status\":\"passed\",\"assertions\":%u}\n",checks);return 0;
}
