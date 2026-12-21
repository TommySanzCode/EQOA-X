#include "runtime.hpp"
#include <cstdio>
#include <cstring>
#include <initializer_list>
using namespace eqoa::ntgui_runtime;
static void put(Object o,unsigned at,Word value){std::memcpy(o.data+at,&value,4);}
static Word next(Word& value){value^=value<<13;value^=value>>17;value^=value<<5;return value;}
static bool write_image(std::FILE*f,Storage&s){return std::fwrite(s.arena,1,8192,f)==8192&&std::fwrite(s.factory.classes,1,sizeof(s.factory.classes),f)==sizeof(s.factory.classes)&&std::fwrite(s.geometry_globals,1,sizeof(s.geometry_globals),f)==sizeof(s.geometry_globals);}
int main(int argc,char**argv){
 if(argc!=3&&argc!=4)return 2;const bool visibility=argc==4&&std::strcmp(argv[3],"visibility")==0;auto*before=std::fopen(argv[1],"wb");auto*after=std::fopen(argv[2],"wb");if(!before||!after)return 3;
 for(Word index=0;index<320;++index){
  static Storage storage;static std::uint8_t arena[8192];std::memset(arena,0,sizeof(arena));Runtime runtime;if(runtime.bind(storage,arena,sizeof(arena),640,448)!=Fault::Ok)return 4;
  static const std::uint8_t name[]="source fixture";const eqoa::ntgui_factory::Request request{0x1c2d08,0,{name,sizeof(name)},nullptr,0};Word ids[3];
  for(auto&id:ids)if(runtime.construct(request,id)!=Fault::Ok)return 5;
  Word seed=0x150ba0+index;for(auto id:ids){auto o=runtime.find(id);for(unsigned off: {0x5a0u,0x5a4u,0x5acu,0x5b0u,0x5d4u,0x810u,0x814u,0x818u,0x81cu,0x820u,0x824u,0x828u,0x82cu,0x830u,0x834u,0x838u,0x83cu,0x858u}){
    Word value=next(seed);if(index<64){const Word special[]={0,1,0xffffffff,0x7fffffff,0x80000000};value=special[value%5];}else if(index<256)value=Word(std::int32_t(value%200001)-100000);put(o,off,value);
   }}
  // Authored owned graph fixtures include an inactive list node: the original
  // context traversal still propagates into its composite child.
  if(!visibility&&(index&1)){const Word node=0x4000000+Word(storage.arena_used);auto child=runtime.find(ids[1]);Object list{node,arena+storage.arena_used,32};storage.arena_used+=32;
   put(list,0,0);put(list,8,ids[1]+0x840);put(list,12,ids[1]+0x840);put(list,16,ids[2]);put(child,0x848,node);put(child,0x84c,node);put(child,0x854,1);put(runtime.find(ids[2]),0x50,ids[1]);
  }
  Word header[8]={0x150ba0,ids[0],1,ids[1],0,0,0,Word(storage.arena_used)};
  if(index%3==0){header[0]=0x150a60;header[1]=ids[1];header[2]=3;header[3]=next(seed);header[4]=next(seed);header[5]=ids[0]+0x818;}
  if(visibility){
   put(runtime.find(ids[2]),0x4c,0x1c28b0);
   for(unsigned i=0;i<2;++i){auto parent=runtime.find(ids[i]),child=runtime.find(ids[i+1]);put(child,0x50,ids[i]);put(child,0x5fc,index%13==0?1:0);
    Object node{Word(0x4000000+storage.arena_used),arena+storage.arena_used,32};storage.arena_used+=32;put(node,0,index%3);put(node,8,ids[i]+0x840);put(node,12,ids[i]+0x840);put(node,16,ids[i+1]);put(parent,0x848,node.id);put(parent,0x84c,node.id);put(parent,0x854,index%17==0?0:1);
   }
   const Word entries[]={0x14e9e4,0x151370,0x15018c,0x14eb04};header[0]=entries[index%4];header[1]=ids[(index%4==1||index%4==2)?0:(index/4)%3];header[2]=0;header[3]=header[4]=header[5]=0;header[7]=Word(storage.arena_used);
  }
  if(std::fwrite(header,4,8,before)!=8||!write_image(before,storage))return 6;
  if(runtime.execute(header[0],header[1],header+3,header[2])!=Fault::Ok){const auto f=runtime.failure();std::printf("FAIL %u %x %x %u\n",index,f.entry,f.object,Word(f.fault));return 7;}
  if(!write_image(after,storage))return 8;
 }
 if(std::fclose(before)||std::fclose(after))return 9;return 0;
}
