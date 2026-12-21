#include "timers.hpp"
#include <iostream>
#include <sstream>
#include <string>
#include <vector>
#include <array>
#include <cstring>
namespace T=eqoa::ntgui_canonical_timers;
using U=std::uint64_t;constexpr unsigned count=12;constexpr T::Id first=0x2200000,queue=0x2100000;
struct Host {
 alignas(8) std::uint8_t queue_image[4096]{};alignas(8) T::Word nodes[count][8]{};bool live[count]{};T::Word clock=0,balance=0;T::State state;T::Region regions[3];T::World world;T::Services api;
 std::vector<U>trace;std::vector<std::array<U,5>>actions;
 Host();
 template<class V>V get(unsigned off){V v;std::memcpy(&v,queue_image+off,sizeof v);return v;}
 template<class V>void put(unsigned off,V v){std::memcpy(queue_image+off,&v,sizeof v);}
 bool execute(T::Word entry,const T::Arguments&args,T::Id&result){T::Result out;const auto status=T::run(state,world,api,entry,queue,args,out);if(status!=T::Status::Ok){std::cerr<<"status "<<unsigned(status)<<" at "<<state.failed_at<<'\n';return false;}result=entry==0x151b00?out.timer:0;return true;}
};
bool live(void*p,T::Id id,bool&out){auto&h=*static_cast<Host*>(p);if(id<first||id>=first+count*32||(id-first)%32)return false;out=h.live[(id-first)/32];return true;}
bool allocate(void*p,T::Word bytes,T::Id&out){auto&h=*static_cast<Host*>(p);++h.balance;out=0;for(unsigned i=0;i<count;++i)if(!h.live[i]){out=first+i*32;h.live[i]=true;break;}h.trace.insert(h.trace.end(),{2,bytes,out});return true;}
bool release(void*p,T::Id id){auto&h=*static_cast<Host*>(p);if(id<first||id>=first+count*32||!h.live[(id-first)/32])return false;h.live[(id-first)/32]=false;--h.balance;h.trace.insert(h.trace.end(),{3,id});return true;}
bool error(void*p,T::Id text){auto&h=*static_cast<Host*>(p);h.trace.insert(h.trace.end(),{4,text});return true;}
void observe(void*p,T::Word raw){auto&h=*static_cast<Host*>(p);h.trace.insert(h.trace.end(),{1,raw});}
bool call(void*p,T::Id function,U widget,U userdata,T::Id payload){auto&h=*static_cast<Host*>(p);h.trace.insert(h.trace.end(),{5,function,widget,userdata,payload});std::vector<std::array<U,5>>actions;
 for(auto it=h.actions.begin();it!=h.actions.end();)if((*it)[0]==function){actions.push_back(*it);it=h.actions.erase(it);}else ++it;
 for(auto a:actions){const auto kind=a[1],x=a[2],y=a[3],z=a[4];T::Id result=0;T::Arguments args;
  if(kind==1)h.clock=T::Word(x);
  else if(kind==2){args.delay=x;args.widget=0x81234567;args.userdata=z;args.function=T::Id(y);if(!h.execute(0x151b00,args,result))return false;h.trace.insert(h.trace.end(),{6,result});}
  else if(kind==3){args.timer=T::Id(x);if(!h.execute(0x151b6c,args,result))return false;}
  else if(kind==4)h.nodes[(x-first)/32][7]=T::Word(y);
  else if(kind==5){h.nodes[(x-first)/32][0]=T::Word(y);h.nodes[(x-first)/32][1]=T::Word(y>>32);}
  else if(kind==6)h.put<U>(0xfc0,x);
 }return true;
}
Host::Host():regions{{queue,queue_image,sizeof queue_image},{first,reinterpret_cast<std::uint8_t*>(nodes),sizeof nodes},{0x502efc,reinterpret_cast<std::uint8_t*>(&clock),4}},world{regions,3},api{this,::live,allocate,release,error,call,observe}{state.budget=100000;}
void snapshot(Host&h,T::Id result){std::cout<<result<<' '<<h.get<T::Word>(0xfbc)<<' '<<h.get<U>(0xfc0)<<' '<<h.clock<<" 0 "<<h.balance;
 for(unsigned i=0;i<count;++i){std::cout<<' '<<h.live[i];for(auto v:h.nodes[i])std::cout<<' '<<v;}std::cout<<' '<<h.trace.size();for(auto v:h.trace)std::cout<<' '<<v;for(unsigned off=0;off<4096;off+=4)std::cout<<' '<<h.get<T::Word>(off);std::cout<<'\n';
}
int main(){Host h;std::string line;while(std::getline(std::cin,line)){std::istringstream in(line);char op;in>>op;std::vector<U>v;U value;while(in>>value)v.push_back(value);h.trace.clear();
 if(op=='N'){const auto i=v[0];h.live[i]=v[1]!=0;for(unsigned j=0;j<8;++j)h.nodes[i][j]=T::Word(v[j+2]);continue;}
 if(op=='S'){h.put<T::Word>(0xfbc,T::Word(v[0]));h.put<U>(0xfc0,v[1]);h.clock=T::Word(v[2]);continue;}
 if(op=='K'){h.clock=T::Word(v[0]);continue;}if(op=='P'){h.actions.push_back({v[0],v[1],v[2],v[3],v[4]});continue;}
 T::Arguments args;T::Id result=0;T::Word entry=0;if(op=='A'){entry=0x151b00;args.delay=v[0];args.widget=T::Id(v[1]);args.userdata=v[2];args.function=T::Id(v[3]);}
 else if(op=='C'){entry=0x151b6c;args.timer=T::Id(v[0]);}else if(op=='T')entry=0x151bd8;else return 3;
 if(!h.execute(entry,args,result))return 4;snapshot(h,result);
 }return 0;
}
