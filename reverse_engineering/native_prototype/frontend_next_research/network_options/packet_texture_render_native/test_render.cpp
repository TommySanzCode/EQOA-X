#include "render.hpp"
#include <array>
#include <cstdio>
#include <cstring>
#include <vector>
using namespace eqoa::ntgui_packet_texture_render;
namespace {
unsigned checks=0;
#define CHECK(x) do{++checks;if(!(x)){std::printf("failed line %u: %s\n",__LINE__,#x);return false;}}while(false)
struct Fixture {
 std::vector<std::uint8_t> vram=std::vector<std::uint8_t>(VramBytes,0x29),resident=std::vector<std::uint8_t>(ResidentBytes),scratch=std::vector<std::uint8_t>(VramBytes),scratchbits=std::vector<std::uint8_t>(ResidentBytes);
 std::array<std::uint8_t,4096> packet{};std::array<std::uint8_t,64> queue{};
 std::array<std::uint8_t,256> image{};std::array<std::uint8_t,16*16*4> pixels{};
 Region region[2]{};Source source{};World world{};Images images{};Storage storage{};Target target{};State state{};
 Fixture(){region[0]={0x10000,packet.data(),packet.size()};region[1]={0x20000,queue.data(),queue.size()};world={region,2};source={0x30000,image.data(),image.size()};images={&source,1};storage={{vram.data(),vram.size()},{resident.data(),resident.size()},{scratch.data(),scratch.size()},{scratchbits.data(),scratchbits.size()}};target={pixels.data(),pixels.size(),16,16,64};state.context.origin_x16=state.context.origin_y16=0;state.context.right=state.context.bottom=15;for(unsigned y=0;y<8;++y)for(unsigned x=0;x<8;++x){auto*p=image.data()+(y*8+x)*4;p[0]=std::uint8_t(16+x*20);p[1]=std::uint8_t(24+y*20);p[2]=std::uint8_t(x*7+y*5);p[3]=128;}pixels.fill(37);}
 void value(std::size_t off,Value v){std::memcpy(packet.data()+off,&v,8);}
 void qvalue(std::size_t off,Value v){std::memcpy(queue.data()+off,&v,8);}
 void ad(std::size_t&off,Value v,Value a){value(off,v);value(off+8,a);off+=16;}
 void finish(std::size_t off){value(off,0x60000000);qvalue(0,0x0001000050000000ull);qvalue(16,0x70000000);}
 void setup(bool upload=true,bool visible=true,bool split=false,bool inline_image=false){packet.fill(0);queue.fill(0);std::size_t off=0;
  if(upload){value(0,0x10000007);value(8,0x5000000700000000ull);off=16;ad(off,0x1000000000008005ull,14);ad(off,0,0x3f);ad(off,0x0001300000000000ull,0x50);ad(off,0x0000000800000008ull,0x52);ad(off,0,0x51);ad(off,0,0x53);ad(off,0x0800000000008010ull,0);
   if(inline_image){value(off,0x10000010);value(off+8,0x5000001000000000ull);std::memcpy(packet.data()+off+16,image.data(),256);off+=272;}
   else if(split){value(off,0x0003000030000008ull);value(off+8,0x5000000800000000ull);off+=16;value(off,0x0003008030000008ull);value(off+8,0x5000000800000000ull);off+=16;}
   else{value(off,0x0003000030000010ull);value(off+8,0x5000001000000000ull);off+=16;}
  }
  value(off,0x10000014);value(off+8,0x5000001400000000ull);off+=16;ad(off,0x1000000000008013ull,14);
  ad(off,0x2006000000000000ull|(1ull<<34)|(3ull<<26)|(3ull<<30)|(1ull<<14)|0x3000,0x86); // TCC1,TFX0,8x8,PSMCT32
  // Unused palette fields carry original-style bits but are ignored for32bpp.
  ad(off,0x1000000061ull,0x94);ad(off,0xd,0xc7);ad(off,5,0x88);ad(off,0x8000000044ull,0xc2);ad(off,0,0x49);ad(off,0x15c,0);
  const Word xy[4][2]={{2,3},{10,3},{2,11},{10,11}};const Word uv[4][2]={{8,8},{136,8},{8,136},{136,136}};
  for(unsigned k=0;k<4;++k){ad(off,visible?0x80808080ull:0x00808080ull,1);ad(off,uv[k][0]|(Value(uv[k][1])<<16),3);ad(off,xy[k][0]*16|(Value(xy[k][1]*16)<<16),5);}finish(off);
 }
 Status run(){return consume(state,world,0x20000,images,storage,target);}
 bool unchanged(){for(auto c:vram)if(c!=0x29)return false;for(auto c:resident)if(c)return false;for(auto c:pixels)if(c!=37)return false;return state.calls==0&&state.uploaded_pixels==0;}
};
bool tests(){
 Fixture f;f.setup();CHECK(f.run()==Status::Ok);CHECK(f.state.uploads==1&&f.state.uploaded_pixels==64);CHECK(f.state.covered_pixels==64&&f.state.triangles==2&&f.state.pixels==64);
 for(unsigned y=0;y<8;++y)for(unsigned x=0;x<8;++x){CHECK(!std::memcmp(f.pixels.data()+((y+3)*16+x+2)*4,f.image.data()+(y*8+x)*4,4));const auto word=address32(0x3000,1,x,y);CHECK(!std::memcmp(f.vram.data()+word*4,f.image.data()+(y*8+x)*4,4));}
 // A later draw owns a copy in VRAM; changing or removing the borrowed image
 // span after upload cannot change it. No upload occurs in the second queue.
 auto first=f.pixels;f.image.fill(0);f.setup(false);f.images={nullptr,0};f.pixels.fill(37);CHECK(f.run()==Status::Ok);CHECK(first==f.pixels);CHECK(f.state.uploaded_pixels==64&&f.state.pixels==128);
 Fixture split;split.setup(true,true,true);CHECK(split.run()==Status::Ok);CHECK(split.pixels==first);
 Fixture in;in.setup(true,true,false,true);CHECK(in.run()==Status::Ok);CHECK(in.pixels==first);
 Fixture transparent;transparent.setup(true,false);CHECK(transparent.run()==Status::Ok);CHECK(transparent.state.covered_pixels==64&&transparent.state.texture_taps==64&&transparent.state.pixels==0);
 for(auto c:transparent.pixels)CHECK(c==37);
 // Unknown contributing texture contents stay an error even for alpha zero.
 Fixture missing;missing.setup(false,false);CHECK(missing.run()==Status::UnresidentTextureTap);CHECK(missing.unchanged());CHECK(missing.state.failed_at!=0);
 Fixture ref;ref.setup();ref.source.bytes=240;CHECK(ref.run()==Status::UnmappedImage);CHECK(ref.unchanged());
 Fixture bad;bad.setup();bad.value(112,0x080000000000800full);CHECK(bad.run()==Status::UnsupportedGIF);CHECK(bad.unchanged());
 Fixture corrupt;corrupt.setup();corrupt.qvalue(16,0xdeadbeef);CHECK(corrupt.run()==Status::UnsupportedDMA);CHECK(corrupt.unchanged());
 Fixture dir;dir.setup();dir.value(96,1);CHECK(dir.run()==Status::UnsupportedTransfer);CHECK(dir.unchanged());
 Fixture psm;psm.setup();psm.value(48,0x0101300000000000ull);CHECK(psm.run()==Status::UnsupportedTransfer);CHECK(psm.unchanged());
 Fixture over;over.setup();over.value(64,0x0000000800000009ull);over.value(144,0x60000000);over.value(152,0);CHECK(over.run()==Status::IncompleteTransfer);CHECK(over.unchanged());
 Fixture context;context.setup();context.state.context.test=0;CHECK(context.run()==Status::UnsupportedContext);CHECK(context.unchanged());
 Fixture alias;alias.setup();alias.storage.scratch_vram=alias.storage.vram;CHECK(alias.run()==Status::InvalidOwnership);CHECK(alias.unchanged());CHECK(alias.state.status==Status::Ok);
 Fixture target;target.setup();target.target.bytes=3;CHECK(target.run()==Status::InvalidTarget);CHECK(target.unchanged());
 Fixture stale;stale.setup();stale.state.status=Status::UnmappedPacket;CHECK(stale.run()==Status::UnmappedPacket);CHECK(stale.unchanged());
 // Actual GS wrapping and pitch are checked separately against frozen tables
 // by test_render.py; these edge checks guard the native test's own fixture.
 CHECK(address32(0,1,0,0)==0);CHECK(address32(0,1,63,31)==2047);CHECK(address32(0,2,0,32)==4096);CHECK(address32(16383,1,1,0)==1048513);CHECK(address32(16383,1,8,0)==0);
 return true;
}
}
int main(int argc,char**argv){if(!tests())return 1;
 if(argc>=2){auto*f=std::fopen(argv[1],"wb");if(!f)return 2;for(Word base:{0u,1u,31u,32u,0x3000u,16383u})for(Word pitch:{1u,2u,7u,63u})for(Word y=0;y<128;++y)for(Word x=0;x<256;++x){const auto p=address32(base,pitch,x,y);if(std::fwrite(&p,4,1,f)!=1)return 3;}if(std::fclose(f))return 4;}
 if(argc>=3){auto*out=std::fopen(argv[2],"wb");if(!out)return 5;Fixture f;
  for(Word du:{0u,3u,8u,15u})for(Word dv:{0u,3u,8u,15u})for(Word flip=0;flip<4;++flip)for(Word mode=0;mode<2;++mode)for(Word alpha:{0u,1u,64u,128u,192u,255u}){
   f.state=State{};f.state.context.origin_x16=f.state.context.origin_y16=0;f.state.context.right=f.state.context.bottom=15;f.resident.assign(ResidentBytes,0);f.pixels.fill(37);f.setup();
   // Original-style packed UV/RGBA material with controlled test variations.
   std::size_t at=160+16;for(unsigned n=0;n<19;++n,at+=16){Value id=0;std::memcpy(&id,f.packet.data()+at+8,8);
    if(id==0x88)f.value(at,mode?5:0);
    if(id==1)f.value(at,0x808080ull|(Value(alpha)<<24));
   }
   const Word xy[4][2]={{0,0},{8,0},{0,8},{8,8}};at=160+16+7*16;
   for(unsigned k=0;k<4;++k){const Word u=du+16*((flip&1)?8-xy[k][0]:xy[k][0]),v=dv+16*((flip&2)?8-xy[k][1]:xy[k][1]);f.value(at+16,u|(Value(v)<<16));at+=48;}
   if(f.run()!=Status::Ok){std::printf("sweep failure %u %u %u %u %u status %u at %x\n",du,dv,flip,mode,alpha,Word(f.state.status),f.state.failed_at);return 6;}
   const Word h[]={du,dv,flip,mode,alpha,Word(f.state.pixels),Word(f.state.texture_taps),Word(f.state.covered_pixels)};
   if(std::fwrite(h,sizeof h,1,out)!=1||std::fwrite(f.pixels.data(),f.pixels.size(),1,out)!=1)return 7;
  }if(std::fclose(out))return 8;
 }
 std::printf("%u assertions passed\n",checks);return 0;
}
