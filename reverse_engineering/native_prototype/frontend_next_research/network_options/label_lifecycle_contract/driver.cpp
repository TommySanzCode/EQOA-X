#include "../label_lifecycle_native/label.hpp"
#include "../label_lifecycle_native/font_measure.hpp"
#include "../label_backend_contract/native/backend.hpp"
#include <array>
#include <vector>
#include <string>
#include <fstream>
#include <iostream>
#include <iterator>
#include <cstring>
namespace l=eqoa::ntgui_label;namespace c=eqoa::ntgui_callbacks;namespace b=eqoa::ntgui_label_backend;
using W=l::Word;
constexpr W OBJ=0x2550000,BODY=0x2560000,ELL=0x2570000,CP1=0x2580000,CP2=0x2590000;
struct Context {
 std::array<unsigned char,2528> image{};std::array<std::array<unsigned char,512>,4> strings{};
 std::vector<unsigned char> font;std::vector<std::array<W,4>> events;
 c::Node nodes[2]{};c::Frame frames[16]{};c::State cs{c::Status::Ok,0,10000};c::Storage pool{nodes,2,frames,16,&cs};
 c::Services cf{};l::Services services{};l::State state{};eqoa::ntgui_text_draw::State draw{-1,1,0x7fffffff,0,0,0};
 W flags=15,token=0x81abcdef,alloc_fail=0,allocations=0,mutation_at=0,mutation_addr=0,mutation_word=0;
 W bounds[4]{0,0,0,0x43214000};
 Context(){for(W i=0;i<image.size();++i)image[i]=(i*29+0xa5)&255;for(W n=0;n<2;++n){nodes[n].id=0x60000+n*0x40;auto*p=reinterpret_cast<unsigned char*>(nodes[n].words);for(W i=0;i<32;++i)p[i]=(i*17+0x53)&255;nodes[n].words[0]=0;} cf.user=this;cf.release=release;services.user=this;services.resolve=resolve;services.allocate=allocate;services.release=release;services.callbacks=&pool;services.callback_services=&cf;configure();}
 unsigned char* address(W at,std::size_t n){if(at>=OBJ&&std::uint64_t(at)+n<=OBJ+image.size())return image.data()+at-OBJ;for(W i=0;i<4;++i){W id=BODY+i*0x10000;if(at>=id&&std::uint64_t(at)+n<=id+512)return strings[i].data()+at-id;}for(auto&node:nodes)if(at>=node.id&&std::uint64_t(at)+n<=node.id+32)return reinterpret_cast<unsigned char*>(node.words)+at-node.id;return nullptr;}
 void mutate(){if(mutation_at&&events.size()==mutation_at){auto*p=address(mutation_addr,4);if(!p)std::abort();std::memcpy(p,&mutation_word,4);}}
 static Context& ctx(void*p){return *static_cast<Context*>(p);}
 static bool resolve(void*p,W id,l::String&out){auto&x=ctx(p);for(W i=0;i<4;++i){W base=BODY+i*0x10000;if(id>=base&&id<base+512){out={id,x.strings[i].data()+id-base,512-(id-base)};return true;}}return false;}
 static bool allocate(void*p,W size,l::String&out){auto&x=ctx(p);++x.allocations;W id=x.alloc_fail==x.allocations?0:(x.allocations==1?CP1:CP2);x.events.push_back({1,size,id,0});x.mutate();if(id)resolve(p,id,out);else out={};return true;}
 static bool release(void*p,W id){auto&x=ctx(p);x.events.push_back({5,id,0,0});x.mutate();return true;}
 static bool get_token(void*p,W&out){auto&x=ctx(p);x.events.push_back({2,0,0,0});out=(x.flags&16)?b::context_token():x.token;x.mutate();return true;}
 static bool get_info(void*p,l::Span out){auto&x=ctx(p);x.events.push_back({3,OBJ+0x938,0,0});if(x.flags&16){b::Result r;auto collection=(x.flags&32)?b::Bytes{}:b::Bytes{x.font.data(),x.font.size()};if(b::context_info(collection,{out.data,out.bytes},r)!=b::Status::Ok)return false;}else for(W i=0;i<12;++i){W word=0x40000000+i;std::memcpy(out.data+4*i,&word,4);}x.mutate();return true;}
 static bool measure(void*p,W id,W scale,W spacing,W(&out)[4]){auto&x=ctx(p);x.events.push_back({4,id,scale,spacing});x.mutate();if(x.flags&8){l::FontMeasurement f{{x.font.data(),x.font.size()},&x.draw,&x,resolve};return l::measure_font(f,id,scale,spacing,out)==l::Status::Ok;}std::memcpy(out,x.bounds,16);return true;}
 void configure(){services.context_token=(flags&1)?get_token:nullptr;services.context_info=(flags&2)?get_info:nullptr;services.measure=(flags&4)?measure:nullptr;}
 void output(){std::cout<<std::hex<<W(state.status);auto words=[](const void*p,std::size_t bytes){for(std::size_t i=0;i<bytes;i+=4){W w;std::memcpy(&w,static_cast<const unsigned char*>(p)+i,4);std::cout<<' '<<w;}};words(image.data(),image.size());words(strings[2].data(),512);words(strings[3].data(),512);for(auto&n:nodes)words(n.words,32);words(&draw,sizeof(draw));std::cout<<' '<<events.size();for(auto&e:events)words(e.data(),16);std::cout<<'\n';}
};
int main(int argc,char**argv){if(argc!=2)return 2;Context x;std::ifstream f(argv[1],std::ios::binary);x.font.assign(std::istreambuf_iterator<char>(f),{});if(x.font.empty())return 3;char command;std::cin>>std::hex;while(std::cin>>command){W a,b,c;if(command=='T'){std::string s;std::cin>>a>>s;auto*p=x.address(a,s.size()/2);if(!p)return 4;for(std::size_t i=0;i<s.size();i+=2)p[i/2]=static_cast<unsigned char>(std::stoul(s.substr(i,2),nullptr,16));}else if(command=='W'){std::cin>>a>>b;auto*p=x.address(a,4);if(!p)return 5;std::memcpy(p,&b,4);}else if(command=='G'){std::cin>>x.flags>>x.token>>x.alloc_fail;x.configure();}else if(command=='B'){for(auto&w:x.bounds)std::cin>>w;}else if(command=='M'){std::cin>>x.mutation_at>>x.mutation_addr>>x.mutation_word;}else if(command=='C'){std::cin>>a>>b>>c;W d;std::cin>>d;std::memcpy(&x.draw.cached_scale,&a,4);std::memcpy(&x.draw.effective_scale,&b,4);std::memcpy(&x.draw.cached_spacing,&c,4);std::memcpy(&x.draw.pixel_spacing,&d,4);}else if(command=='R'){std::cin>>a;l::run(x.state,x.services,a,{OBJ,x.image.data(),x.image.size()});x.output();}else return 6;}return 0;}
