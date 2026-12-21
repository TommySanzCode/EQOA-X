#include "callbacks.hpp"
#include <cstdlib>
#include <iostream>
#include <vector>
using namespace eqoa::ntgui_callbacks;
constexpr Id NODE_BASE=0x60000,HEADS=0x70000;
struct Context {
 Node nodes[32];Frame frames[128];State state{Status::Ok,0,100000};Storage storage{nodes,32,frames,128,&state};Services services{this,allocate,release,call};
 Id heads[64]{},result=0x12345678,allocate_id=0;
 std::vector<Word> events;Word calls=0,mutation_at=0,mutation_address=0,mutation_value=0,nested_at=0;Id nested_head=0,nested_widget=0,nested_payload=0;
 Context(){for(Word i=0;i<32;++i){nodes[i].id=NODE_BASE+i*64;for(Word w=0;w<8;++w)nodes[i].words[w]=0xa5317900u+i*89+w*17;}}
 void write(Id address,Word value){
  if(address>=HEADS&&address<HEADS+sizeof(heads)&&!(address&3)){heads[(address-HEADS)/4]=value;return;}
  for(auto&n:nodes)if(address>=n.id&&address<n.id+32&&!(address&3)){n.words[(address-n.id)/4]=value;return;}
  std::exit(2);
 }
 void mutate(){if(mutation_at&&events.size()/6==mutation_at)write(mutation_address,mutation_value);}
 static Context& self(void*p){return *static_cast<Context*>(p);}
 static bool allocate(void*p,Word bytes,Id&result){auto&c=self(p);result=c.allocate_id;c.events.insert(c.events.end(),{2,bytes,result,0,0,0});return true;}
 static bool release(void*p,Id id){auto&c=self(p);c.events.insert(c.events.end(),{3,id,0,0,0,0});c.mutate();return true;}
 static bool call(void*p,Id function,Id widget,std::uint64_t data,Id payload){auto&c=self(p);c.events.insert(c.events.end(),{1,function,widget,Word(data),Word(data>>32),payload});++c.calls;c.mutate();if(c.nested_at&&c.calls==c.nested_at)invoke(c.storage,c.services,c.nested_head,c.nested_widget,c.nested_payload);return true;}
 void emit(){std::cout<<Word(state.status)<<' '<<result;for(auto&n:nodes)for(auto w:n.words)std::cout<<' '<<w;for(auto h:heads)std::cout<<' '<<h;std::cout<<' '<<events.size()/6;for(auto e:events)std::cout<<' '<<e;std::cout<<'\n';}
};
#ifndef EQOA_CALLBACK_BOUNDARIES
int main(){static Context c;char op;while(std::cin>>op){
 if(op=='W'){Id id;Word word,value;std::cin>>id>>word>>value;c.write(id+word*4,value);}
 else if(op=='H'){Word i;Id id;std::cin>>i>>id;if(i>=64)return 3;c.heads[i]=id;}
 else if(op=='M')std::cin>>c.mutation_at>>c.mutation_address>>c.mutation_value;
 else if(op=='N')std::cin>>c.nested_at>>c.nested_head>>c.nested_widget>>c.nested_payload;
 else if(op=='P'){Id head,function;std::uint64_t data;std::cin>>head>>function>>data>>c.allocate_id;prepend(c.storage,c.services,head,function,data,c.result);c.emit();}
 else if(op=='I'){Id head,widget,payload;std::cin>>head>>widget>>payload;invoke(c.storage,c.services,head,widget,payload);c.emit();}
 else if(op=='D'){Id head;std::cin>>head;destroy(c.storage,c.services,head);c.emit();}
 else if(op=='C'||op=='X'){Word count;std::cin>>count;if(op=='C')clear(c.storage,c.heads,count);else dispose(c.storage,c.services,c.heads,count);c.emit();}
 else return 4;
 }return 0;}
#endif
