#include "../widget_hooks_native/hooks.hpp"
#include "../callback_lists_native/callbacks.hpp"
#include <array>
#include <vector>
#include <iostream>
#include <cstring>
namespace h=eqoa::ntgui_widget_hooks;namespace c=eqoa::ntgui_callbacks;using W=h::Word;
constexpr W OBJ=0x2500000,CL1=0x800000,CL2=0x800200,WIDTH=0x502f10,HEIGHT=0x502f14;
struct Context{
 std::array<unsigned char,2608> image{};W classes[2][80]{};
 h::Display display{640,448};h::State state{};h::Services services{this,packet,resolve,call,callbacks};
 c::Node nodes[32]{};c::Frame frames[128]{};c::State cs{c::Status::Ok,0,100000};c::Storage storage{nodes,32,frames,128,&cs};c::Services callback_services{this,nullptr,nullptr,callback};
 std::vector<std::array<W,6>> events;W mutation_at=0,mutation_address=0,mutation_value=0,payload=0;
 Context(){for(W i=0;i<image.size();++i)image[i]=(i*29+0xa5)&255;for(W j=0;j<2;++j){for(W i=0;i<80;++i)classes[j][i]=0x3a5f0700+j*43+i*79;classes[j][0x130/4]=0x710100+j*0x80;classes[j][0x12c/4]=0x710140+j*0x80;}for(W i=0;i<32;++i){nodes[i].id=0x60000+i*64;for(W j=0;j<8;++j)nodes[i].words[j]=0xa5317900+i*89+j*17;}write(OBJ+0x4c,CL1);write(OBJ+0x568,0);}
 bool write(W at,W value){if(at&3)return false;if(at>=OBJ&&at+4<=OBJ+image.size()){std::memcpy(image.data()+at-OBJ,&value,4);return true;}if(at==WIDTH){display.width=value;return true;}if(at==HEIGHT){display.height=value;return true;}for(W j=0;j<2;++j){W addr=j?CL2:CL1;if(at>=addr&&at+4<=addr+320){classes[j][(at-addr)/4]=value;return true;}}for(auto&n:nodes)if(at>=n.id&&at+4<=n.id+32){n.words[(at-n.id)/4]=value;return true;}return false;}
 void mutate(){if(mutation_at&&events.size()==mutation_at)if(!write(mutation_address,mutation_value))std::abort();}
 static Context& self(void*p){return *static_cast<Context*>(p);}
 static bool packet(void*p,W entry,h::Object o){auto&x=self(p);x.events.push_back({2,entry,o.id,0,0,0});x.write(o.id+0x634,0xabcdef01);x.mutate();return true;}
 static bool resolve(void*p,W klass,W slot,W&result){auto&x=self(p);if((klass!=CL1&&klass!=CL2)||(slot!=0x130&&slot!=0x12c))return false;result=x.classes[klass==CL2][slot/4];return true;}
 static bool call(void*p,W method,h::Object o){auto&x=self(p);x.events.push_back({3,method,o.id,0,0,0});x.mutate();return true;}
 static bool callback(void*p,W fn,W widget,std::uint64_t user,W payload_id){auto&x=self(p);if(payload_id!=0x2600000)return false;x.events.push_back({1,fn,widget,W(user),W(user>>32),x.payload});x.mutate();return true;}
 static bool callbacks(void*p,W head,h::Object o,W value){auto&x=self(p);x.payload=value;return c::invoke(x.storage,x.callback_services,head,o.id,0x2600000)==c::Status::Ok;}
 void print(){std::cout<<W(state.status);auto words=[](const void*p,std::size_t n){for(std::size_t at=0;at<n;at+=4){W value;std::memcpy(&value,static_cast<const unsigned char*>(p)+at,4);std::cout<<' '<<value;}};words(image.data(),image.size());words(classes,sizeof(classes));words(&display,sizeof(display));for(auto&n:nodes)words(n.words,32);std::cout<<' '<<events.size();for(auto&e:events)words(e.data(),sizeof(e));std::cout<<'\n';}
};
int main(){Context x;char command;W a,b;while(std::cin>>command){if(command=='W'){std::cin>>a>>b;if(!x.write(a,b))return 2;}else if(command=='M'){std::cin>>x.mutation_at>>x.mutation_address>>x.mutation_value;}else if(command=='R'){std::cin>>a;h::run(x.state,x.services,a,{OBJ,x.image.data(),x.image.size()},x.display);x.print();}else return 3;}return 0;}
