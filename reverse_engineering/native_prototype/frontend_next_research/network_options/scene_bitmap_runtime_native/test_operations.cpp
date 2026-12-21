#include "runtime.hpp"
#include <cstdio>
#include <cstring>
#include <fstream>
#include <vector>
#include <iterator>
#include <string>
using namespace eqoa::ntgui_scene_bitmap;namespace factory=eqoa::ntgui_bitmap_factory;
static std::vector<std::uint8_t> read(const char* p){std::ifstream f(p,std::ios::binary);return {std::istreambuf_iterator<char>(f),{}};}
static Word get(Object o,unsigned at){Word v;std::memcpy(&v,o.data+at,4);return v;}
int main(int argc,char** argv){
 if(argc!=5)return 2;const auto font=read(argv[1]),ellipsis=read(argv[2]),resource=read(argv[3]);if(font.empty()||ellipsis.size()!=4)return 3;
 static Storage storage;static std::uint8_t arena[2*1024*1024];Runtime runtime;if(runtime.bind(storage,arena,sizeof(arena),640,448)!=Fault::Ok)return 4;
 Resource resources[]={{0x503480,ellipsis.data(),ellipsis.size()},{0x4c6aa0,resource.data(),resource.size()}};const eqoa::ntgui_text_draw::State cache{0,1,0,0,0,0};
 if(runtime.text_resources({font.data(),font.size()},resources,2,cache)!=Fault::Ok)return 5;
 const unsigned char name[]="Property owner";factory::Property initial[]={{13,640},{15,448},{0x14,0}};Word root=0,shell=0,button=0;
 if(runtime.construct({0x1c2a20,0,{name,sizeof(name)},initial,3},root)!=Fault::Ok||runtime.construct({0x1c2d08,root,{name,sizeof(name)},initial,3},shell)!=Fault::Ok||runtime.construct({0x1c6400,shell,{name,sizeof(name)},nullptr,0},button)!=Fault::Ok)return 6;
 std::vector<std::uint8_t> before(sizeof(storage.factory.classes)+sizeof(storage.geometry_globals)+sizeof(storage.index.bytes)+sizeof(arena));
 for(unsigned test=0;test<5;++test){
  std::size_t at=0;auto copy=[&](const void* p,std::size_t n){std::memcpy(before.data()+at,p,n);at+=n;};copy(storage.factory.classes,sizeof(storage.factory.classes));copy(storage.geometry_globals,sizeof(storage.geometry_globals));copy(storage.index.bytes,sizeof(storage.index.bytes));copy(arena,sizeof(arena));
  Word header[14]{};header[0]=test==0?0:test==4?2:1;header[1]=test==0?shell:button;header[6]=Word(storage.arena_used);header[12]=storage.index.id;header[13]=storage.packets.context;std::uint64_t value=0;Fault status;
  if(test==0){header[2]=0x11;factory::Property p{0x11,0};status=runtime.properties(shell,&p,1,value);}
  else if(test==4){header[2]=0x4c8110;status=runtime.bind_help(button,header[2]);}
  else {header[2]=test==3?0x7fffffff:0x58;header[3]=test==2?0:0x136e68;header[4]=0x55667788;header[5]=0x11223344;Word result=0xabcdef01;status=runtime.register_event(button,header[2],header[3],std::uint64_t(header[4])|std::uint64_t(header[5])<<32,result);value=result;}
  if(status!=Fault::Ok)return 7;header[7]=Word(storage.arena_used);header[8]=Word(value);header[9]=Word(value>>32);header[10]=Word(status);header[11]=storage.registrations;
  const auto filename=std::string(argv[4])+"_"+std::to_string(test)+".bin";auto* f=std::fopen(filename.c_str(),"wb");if(!f)return 8;
  std::fwrite(header,sizeof(header),1,f);std::fwrite(before.data(),sizeof(storage.factory.classes)+sizeof(storage.geometry_globals)+sizeof(storage.index.bytes)+header[7],1,f);
  std::fwrite(storage.factory.classes,sizeof(storage.factory.classes),1,f);std::fwrite(storage.geometry_globals,sizeof(storage.geometry_globals),1,f);std::fwrite(storage.index.bytes,sizeof(storage.index.bytes),1,f);std::fwrite(arena,header[7],1,f);if(std::fclose(f))return 9;
 }
 if(get(runtime.find(shell),0x5f8)!=0||storage.property_allocations!=storage.property_releases||storage.property_depth)return 10;
 std::printf("five actual owner operations recorded; initialized Shell+c8=%08x\n",storage.factory.classes[5].words[0xc8/4]);return 0;
}
