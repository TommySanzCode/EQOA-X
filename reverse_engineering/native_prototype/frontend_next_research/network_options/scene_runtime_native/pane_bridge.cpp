#include "runtime.hpp"
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_runtime;
static Word read(Object o,unsigned at){Word v;std::memcpy(&v,o.data+at,4);return v;}
static void put(Object o,unsigned at,Word v){std::memcpy(o.data+at,&v,4);}
static Word next(Word&v){v^=v<<13;v^=v>>17;v^=v<<5;return v;}
static bool image(std::FILE*f,Storage&s){return std::fwrite(s.arena,1,32768,f)==32768&&std::fwrite(s.factory.classes,1,sizeof(s.factory.classes),f)==sizeof(s.factory.classes)&&std::fwrite(s.geometry_globals,1,sizeof(s.geometry_globals),f)==sizeof(s.geometry_globals);}
int main(int argc,char**argv){if(argc!=3)return 2;auto*before=std::fopen(argv[1],"wb"),*after=std::fopen(argv[2],"wb");if(!before||!after)return 3;
 for(Word i=0;i<320;++i){static Storage s;static std::uint8_t arena[32768];std::memset(arena,0,sizeof(arena));Runtime r;if(r.bind(s,arena,sizeof(arena),640,448)!=Fault::Ok)return 4;
  static const std::uint8_t name[]="pane";eqoa::ntgui_factory::Request request{0x1c7478,0,{name,sizeof(name)},nullptr,0};Word pane=0;if(r.construct(request,pane)!=Fault::Ok)return 5;auto o=r.find(pane);Word seed=0x166bec+i;
  const unsigned fields[]={0x5a0,0x5a4,0x5ac,0x5b0,0x5d4,0x5eb0,0x5eb4,0x5eb8,0x5ebc,0x5ed0};
  for(auto off:fields){Word value=next(seed);if(i<64){const Word special[]={0,1,0xffffffff,0x80000000,0x7fffffff,0x40000000,0xc0000000};value=special[value%7];}else if(i<256)value=Word(std::int32_t(value%32769)-16384);put(o,off,value);}
  // Successful-original domain: trap cases are tested separately below.
  if((read(o,0x5eb0)+read(o,0x5eb4))*2==0&&std::int32_t(read(o,0x5ac))<0)put(o,0x5ac,0);
  if((read(o,0x5eb8)+read(o,0x5ebc))*2==0&&std::int32_t(read(o,0x5b0))<0)put(o,0x5b0,0);
  const Word header[]={0x166bec,pane,0,0,0,0,0,Word(s.arena_used)};if(std::fwrite(header,4,8,before)!=8||!image(before,s))return 6;
  if(r.execute(0x166bec,pane,nullptr,0)!=Fault::Ok)return 7;if(!image(after,s))return 8;
 }
 for(unsigned axis=0;axis<2;++axis){static Storage s;static std::uint8_t arena[32768];Runtime r;if(r.bind(s,arena,sizeof(arena),640,448)!=Fault::Ok)return 9;
  static const std::uint8_t name[]="trap";eqoa::ntgui_factory::Request request{0x1c7478,0,{name,sizeof(name)},nullptr,0};Word pane=0;if(r.construct(request,pane)!=Fault::Ok)return 10;auto o=r.find(pane);for(unsigned off=0x5eb0;off<=0x5ebc;off+=4)put(o,off,0);put(o,axis?0x5b0:0x5ac,0xffffffff);Word old[4];std::memcpy(old,o.data+0xb8,16);
  if(r.execute(0x166bec,pane,nullptr,0)!=Fault::ArithmeticBoundary||r.failure().entry!=(axis?0x166ca4:0x166c74)||std::memcmp(old,o.data+0xb8,16))return 11;
 }
 if(std::fclose(before)||std::fclose(after))return 12;return 0;
}
