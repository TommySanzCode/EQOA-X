#include "runtime.hpp"
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_scene_root;
namespace factory=eqoa::ntgui_root_factory;
static Storage storage;static unsigned char arena[32768];static Runtime runtime;
static bool save(std::FILE*f){return std::fwrite(arena,1,sizeof arena,f)==sizeof arena&&std::fwrite(storage.factory.classes,1,sizeof storage.factory.classes,f)==sizeof storage.factory.classes&&std::fwrite(storage.geometry_globals,1,sizeof storage.geometry_globals,f)==sizeof storage.geometry_globals;}
int main(int argc,char**argv){
 if(argc!=3)return 2;auto*before=std::fopen(argv[1],"wb");auto*after=std::fopen(argv[2],"wb");if(!before||!after)return 3;
 if(runtime.bind(storage,arena,sizeof arena,640,448)!=Fault::Ok)return 4;
 static const unsigned char name[]="source-owned-order";factory::Property props[]={{8,0},{10,0},{13,640},{15,448},{0x14,0}};
 factory::Request request{0x1c2a20,0,{name,sizeof name},props,5};Word ids[4]{};if(runtime.construct(request,ids[0])!=Fault::Ok)return 5;
 for(unsigned i=1;i<4;++i){request.class_id=0x1c2d08;request.parent=ids[0];if(runtime.construct(request,ids[i])!=Fault::Ok)return 6;}
 for(unsigned n=0;n<128;++n){
  const Word entry=Word(0x14b1a8)*(n%4<2)+Word(0x14cfb8)*(n%4==2)+Word(0x14cf88)*(n%4==3);const Word obj=ids[(n/4+n%3)%4];
  storage.geometry_globals[10]=(n%3==0?0x80000000u:n%3==1?0xffffffffu:0)+n*97;
  // Exercise the original compare-before-refresh branch, including active
  // words other than1; these inputs are explicitly captured before execution.
  if(n%11==0){Word active=2;auto o=runtime.find(obj);std::memcpy(o.data+0xa4,&active,4);}
  Word header[]={entry,obj};if(std::fwrite(header,1,sizeof header,before)!=sizeof header||!save(before))return 7;
  auto status=runtime.execute(entry,obj,nullptr,0);if(status!=Fault::Ok){const auto&f=runtime.failure();std::printf("operation %u failure %u/%08x/%u\n",n,Word(status),f.entry,f.component_status);return 8;}
  if(!save(after))return 9;
 }
 const bool failed=std::ferror(before)||std::ferror(after);std::fclose(before);if(std::fclose(after))return 10;return failed?11:0;
}
