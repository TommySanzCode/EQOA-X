#include "timers.hpp"
#include <iostream>
#include <sstream>
#include <string>
#include <vector>
#include <array>
namespace T=eqoa::ntgui_timers;
using U=std::uint64_t;constexpr unsigned count=12;constexpr T::Id first=0x2200000;
struct Host {
 T::Node nodes[count]{};T::Frame frames[16]{};T::State state{};T::Storage store{nodes,count,frames,16,&state};T::Services service{};
 T::Word clock=0,balance=0;std::size_t cursor=0;std::vector<U> clocks,trace;std::vector<std::array<U,5>> actions;
 Host();
};
bool clock(void* p,T::Word& out){auto& h=*static_cast<Host*>(p);if(h.cursor<h.clocks.size())h.clock=T::Word(h.clocks[h.cursor++]);out=h.clock;h.trace.insert(h.trace.end(),{1,out});return true;}
bool allocate(void* p,T::Word bytes,T::Id& out){auto& h=*static_cast<Host*>(p);++h.balance;out=0;for(auto& n:h.nodes)if(!n.live){out=n.id;break;}h.trace.insert(h.trace.end(),{2,bytes,out});return true;}
bool release(void* p,T::Id id){auto& h=*static_cast<Host*>(p);--h.balance;h.trace.insert(h.trace.end(),{3,id});return true;}
bool error(void* p,T::Id text){auto& h=*static_cast<Host*>(p);h.trace.insert(h.trace.end(),{4,text});return true;}
bool call(void* p,T::Id function,U widget,U userdata,T::Id payload){
 auto& h=*static_cast<Host*>(p);h.trace.insert(h.trace.end(),{5,function,widget,userdata,payload});std::vector<std::array<U,5>> actions;
 for(auto it=h.actions.begin();it!=h.actions.end();)if((*it)[0]==function){actions.push_back(*it);it=h.actions.erase(it);}else ++it;
 for(auto a:actions){const auto kind=a[1],x=a[2],y=a[3],z=a[4];
  if(kind==1)h.clock=T::Word(x);
  else if(kind==2){T::Id result=0;if(T::schedule(h.store,h.service,x,0x81234567,z,T::Id(y),result)!=T::Status::Ok)return false;h.trace.insert(h.trace.end(),{6,result});}
  else if(kind==3){if(T::cancel(h.store,h.service,T::Id(x))!=T::Status::Ok)return false;}
  else if(kind==4)h.nodes[(x-first)/32].words[7]=T::Word(y);
  else if(kind==5){h.nodes[(x-first)/32].words[0]=T::Word(y);h.nodes[(x-first)/32].words[1]=T::Word(y>>32);}
  else if(kind==6)h.state.previous=x;
 }
 return true;
}
Host::Host(){for(unsigned i=0;i<count;++i)nodes[i].id=first+i*32;state.budget=100000;service={this,::clock,allocate,release,error,call};}
void snapshot(Host& h,T::Id result){
 std::cout<<result<<' '<<h.state.head<<' '<<h.state.previous<<' '<<h.clock<<' '<<h.cursor<<' '<<h.balance;
 for(auto& n:h.nodes){std::cout<<' '<<n.live;for(auto w:n.words)std::cout<<' '<<w;}
 std::cout<<' '<<h.trace.size();for(auto w:h.trace)std::cout<<' '<<w;std::cout<<'\n';
}
int main(){Host h;std::string line;while(std::getline(std::cin,line)){std::istringstream in(line);char op;in>>op;std::vector<U> v;U value;while(in>>value)v.push_back(value);h.trace.clear();
 if(op=='N'){auto& n=h.nodes[v[0]];n.live=v[1]!=0;for(unsigned j=0;j<8;++j)n.words[j]=T::Word(v[j+2]);continue;}
 if(op=='S'){h.state.head=T::Id(v[0]);h.state.previous=v[1];h.clock=T::Word(v[2]);continue;}
 if(op=='K'){h.clock=T::Word(v[0]);continue;}if(op=='B'){h.clocks=v;h.cursor=0;continue;}
 if(op=='P'){h.actions.push_back({v[0],v[1],v[2],v[3],v[4]});continue;}
 T::Id result=0;T::Status status=T::Status::Ok;
 if(op=='A')status=T::schedule(h.store,h.service,v[0],T::Id(v[1]),v[2],T::Id(v[3]),result);
 else if(op=='C')status=T::cancel(h.store,h.service,T::Id(v[0]));
 else if(op=='T')status=T::advance(h.store,h.service);else return 3;
 if(status!=T::Status::Ok){std::cerr<<"status "<<unsigned(status)<<" line "<<line<<'\n';return 4;}snapshot(h,result);
 }return 0;}
