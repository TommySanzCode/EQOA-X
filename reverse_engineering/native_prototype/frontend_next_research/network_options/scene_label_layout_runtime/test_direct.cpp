// Authored calls on the real retained graph; not original device navigation.
// Include the fixture translation unit for its identical construction/snapshot
// helpers; the direct-test link deliberately omits the separate fixture.cpp.
#include "fixture.cpp"
#include <fstream>
#include <vector>
#include <string>
#include <iostream>
namespace eqoa::ntgui_scene_label_layout {
std::vector<std::uint8_t> load(const char*p){std::ifstream f(p,std::ios::binary);return {std::istreambuf_iterator<char>(f),{}};}
int direct(int argc,char**argv){
 if(argc!=6)return 1;const auto font=load(argv[1]),ellipsis=load(argv[2]),resource=load(argv[3]),icons=load(argv[4]);
 std::ofstream file(argv[5],std::ios::binary);if(!file)return 2;
 for(unsigned kind=0;kind<12;++kind){
  auto* w=new Work{};auto&s=w->storage;retained::Runtime runtime;
  if(runtime.bind(s,w->arena,sizeof w->arena,640,448)!=retained::Fault::Ok)return 3;
  const retained::Resource spans[]={{0x4c6aa0,resource.data(),resource.size()},{0x503480,ellipsis.data(),ellipsis.size()},{0x1b8e10,icons.data(),icons.size()}};
  const ntgui_text_draw::State cache{0,1,0,0,0,0};if(runtime.text_resources({font.data(),font.size()},spans,3,cache)!=retained::Fault::Ok)return 4;
  const unsigned char name[]="ApplicationShell";ntgui_bitmap_factory::Property properties[]={{8,0},{10,0},{13,640},{15,448},{0x14,0}};Word rootId=0;
  if(runtime.construct({0x1c2a20,0,{name,sizeof name},properties,5},rootId)!=retained::Fault::Ok)return 5;
  Word common[4]{};if(retained::construct_common(runtime,rootId,spans,3,common)!=retained::Fault::Ok)return 6;
  ntgui_scene::Input input;input.root=rootId;std::memcpy(input.text.bytes,resource.data()+0x4f8870-0x4c6aa0,16);std::memcpy(input.pressed.bytes,resource.data()+0x4f8860-0x4c6aa0,16);for(unsigned i=3;i<16;i+=4)input.pressed.bytes[i]=128;std::memcpy(input.decoration,resource.data()+0x4f8980-0x4c6aa0,64);
  if(retained::construct_scene(runtime,input,{spans,3,0x4c6aa0},w->scene)!=retained::SceneFault::Ok)return 7;
  const auto object=runtime.find(0x40082f0);auto put=[&](Word at,Word v){std::memcpy(object.data+at,&v,4);};
  Word entry=0x154684;const Word body=get(object,0x924);auto*text=s.arena+body-0x4000000;
  if(kind==1){std::memcpy(text,"AB",3);put(0x9b4,0);put(0x9d0,0);}
  if(kind==2){entry=0x154988;std::memcpy(text,"Network",8);put(0x5ac,3);put(0x9d0,1);}
  if(kind==3){entry=0x15439c;const unsigned char utf[]={65,0xc3,0xa9,66,0};std::memcpy(text,utf,5);put(0x9d0,0);}
  if(kind==4){entry=0x15439c;put(0x98,0);put(0x97c,0x80000001);put(0x924,0xdeadbeef);}
  if(kind==5){entry=0x154988;put(0x924,0);}
  if(kind==6)put(0x924,0);
  if(kind==7){entry=0x154988;std::memcpy(text,"AB",3);put(0x9b4,2);}
  if(kind==8){entry=0x154988;put(0x924,0xdeadbeef);}
  if(kind==9){entry=0x154988;std::memset(text,65,16);}
  const ntgui_scene_events::Services resources{};auto borrowed=network_font_native::Bytes{font.data(),font.size()};
  if(kind==10)borrowed={reinterpret_cast<const std::uint8_t*>(&runtime),sizeof runtime};
  if(kind==11)borrowed={s.arena,s.arena_bytes};
  const auto bound=w->owner.bind(runtime,s,w->scene.construction.handles.screen,0,640,448,resources,borrowed);
  if(bound!=(kind>=10?OwnerStatus::InvalidBinding:OwnerStatus::Ok))return 8;
  if(kind>=10){delete w;continue;}
  std::vector<std::uint8_t> buffer(2200000);Writer out{buffer.data(),buffer.size()};out.word(0x31444c4c);out.word(kind);out.word(entry);out.word(object.id);out.word(Word(s.arena_used));snapshot(*w,out);
  Value value=0x1122334455667788ull;const auto result=w->owner.layout(entry,object.id,value);
  const bool negative=kind==8||kind==9;
  if((result==OwnerStatus::Ok)==negative){std::cerr<<"case "<<kind<<" result "<<Word(result)<<" at "<<std::hex<<w->owner.failed_entry()<<"\n";return 9;}
  const Word first=w->owner.failed_entry();Value ignored=0;if(negative&&(w->owner.layout(0x154684,object.id,ignored)!=result||w->owner.failed_entry()!=first))return 10;
  snapshot(*w,out);out.span(&value,8);out.span(w->owner.label_observation(),32);if(!out.okay)return 11;
  const Word n=Word(out.used);file.write(reinterpret_cast<const char*>(&n),4);file.write(reinterpret_cast<const char*>(buffer.data()),n);delete w;
 }
 std::cout<<"12 retained graph cases and sticky failure checks passed\n";return file.good()?0:12;
}
}
int main(int argc,char**argv){return eqoa::ntgui_scene_label_layout::direct(argc,argv);}
