#include "callbacks.hpp"
#include <iostream>
#include <vector>
using namespace eqoa::ntgui_scene_events;
struct Host {
 alignas(8) Word nodes[32][16]{};Word heads[64]{};CallbackState state;Region regions[2];World world;CallbackServices api;
 std::vector<Word>events;Word calls=0,mutation_at=0,mutation_address=0,mutation_value=0,nested_at=0;Id nested_head=0;Value nested_widget=0,nested_payload=0;
 Host():regions{{0x60000,reinterpret_cast<std::uint8_t*>(nodes),sizeof nodes},{0x70000,reinterpret_cast<std::uint8_t*>(heads),sizeof heads}},world{regions,2},api{this,live,call}{state.budget=100000;for(Word i=0;i<32;++i)for(Word j=0;j<8;++j)nodes[i][j]=0xa5317900u+i*89+j*17;}
 void write(Id address,Word value){if(address>=0x60000&&address<0x60800&&!(address&3)){nodes[(address-0x60000)/64][((address-0x60000)%64)/4]=value;return;}if(address>=0x70000&&address<0x70100&&!(address&3)){heads[(address-0x70000)/4]=value;return;}std::exit(2);}
 static bool live(void*,Id id,bool&out){out=id>=0x60000&&id<0x60800&&!(id&63);return true;}
 static bool call(void*p,Id function,Value widget,Value data,Value payload){auto&h=*static_cast<Host*>(p);h.events.insert(h.events.end(),{1,function,Word(widget),Word(widget>>32),Word(data),Word(data>>32),Word(payload),Word(payload>>32)});++h.calls;
  if(h.mutation_at&&h.events.size()/8==h.mutation_at)h.write(h.mutation_address,h.mutation_value);
  if(h.nested_at&&h.calls==h.nested_at)return invoke(h.state,h.world,h.api,h.nested_head,h.nested_widget,h.nested_payload)==CallbackStatus::Ok;return true;
 }
 void snapshot(){std::cout<<Word(state.status)<<" 305419896";for(auto&n:nodes)for(unsigned j=0;j<8;++j)std::cout<<' '<<n[j];for(auto v:heads)std::cout<<' '<<v;std::cout<<' '<<events.size()/8;for(auto v:events)std::cout<<' '<<v;std::cout<<'\n';}
};
int main(){Host h;char op;while(std::cin>>op){if(op=='W'){Id id;Word off,v;std::cin>>id>>off>>v;h.write(id+off*4,v);}else if(op=='H'){Word i,v;std::cin>>i>>v;if(i>=64)return 2;h.heads[i]=v;}
 else if(op=='M')std::cin>>h.mutation_at>>h.mutation_address>>h.mutation_value;
 else if(op=='N')std::cin>>h.nested_at>>h.nested_head>>h.nested_widget>>h.nested_payload;
 else if(op=='I'){Id head;Value widget,payload;std::cin>>head>>widget>>payload;const auto status=invoke(h.state,h.world,h.api,head,widget,payload);if(status!=CallbackStatus::Ok){std::cerr<<"callback status "<<Word(status)<<" at "<<h.state.failed_at<<'\n';return 3;}h.snapshot();}else return 4;
 }return 0;
}
