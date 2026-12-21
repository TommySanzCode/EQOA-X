#include "packets.hpp"
#include <cstring>
#include <iostream>
#include <new>
#include <stdexcept>
namespace n=eqoa::ntgui_packets;
unsigned checks=0;
void check(bool v){++checks;if(!v)throw std::runtime_error("packet boundary "+std::to_string(checks));}
struct Owner {
 alignas(16)unsigned char data[0x940];n::Index index{};n::State state{};n::Storage storage{&index,&state};n::Services services{this,allocate};unsigned calls=0;bool recurse=false,zero=false,failed=false;
 Owner(){std::memset(data,0xa5,sizeof data);std::memset(data+0x4ec,0,4);std::memset(index.bytes,0x69,208);}
 static bool allocate(void*p,n::Word bytes,n::Id&id,unsigned char*backing){auto&o=*static_cast<Owner*>(p);++o.calls;check(bytes==208&&backing==o.index.bytes);id=o.zero?0:0x2300000;if(o.recurse)n::initialize(o.storage,o.services,0x14d998,{o.data,sizeof o.data});return !o.failed;}
 n::Status run(unsigned entry=0x14d998,std::size_t bytes=0x940){return n::initialize(storage,services,entry,{data,bytes});}
};
int main(){
 {Owner o;auto s=o.storage;s.index=nullptr;check(n::initialize(s,o.services,0x14d998,{o.data,sizeof o.data})==n::Status::InvalidStorage);check(o.state.status==n::Status::Ok&&o.calls==0);}
 {Owner o;auto s=o.storage;s.state=nullptr;check(n::initialize(s,o.services,0x14d998,{o.data,sizeof o.data})==n::Status::InvalidStorage);check(o.calls==0);}
 for(unsigned kind=0;kind<4;++kind){Owner o;unsigned char copy[sizeof o.data];std::memcpy(copy,o.data,sizeof copy);n::Status expect;
  if(kind==0){expect=n::Status::UnsupportedEntry;check(o.run(0x1234)==expect);}else if(kind==1){expect=n::Status::InvalidObject;check(o.run(0x14d998,0x61f)==expect);}else if(kind==2){expect=n::Status::UnsupportedContext;o.state.context=2;check(o.run()==expect);}else{expect=n::Status::InvalidObject;o.data[0x4ec]=2;copy[0x4ec]=2;check(o.run(0x1566dc)==expect);}
  check(std::memcmp(copy,o.data,sizeof copy)==0&&o.calls==0);check(o.run()==expect);
 }
 {Owner o;o.index.id=1;unsigned char copy[sizeof o.data];std::memcpy(copy,o.data,sizeof copy);check(o.run()==n::Status::InvalidIndex);check(std::memcmp(copy,o.data,sizeof copy)==0&&o.calls==0);}
 //All descriptor/control/object storage pairs are disjoint; reject alias
 //without writing through an untrusted overlapping State.
 for(unsigned kind=0;kind<5;++kind){Owner o;n::Storage storage=o.storage;n::Services services=o.services;const n::Services*vp=&services;
  if(kind==0)storage.index=new(o.data)n::Index{};
  if(kind==1)storage.state=new(o.data)n::State{};
  if(kind==2)vp=new(o.data)n::Services{};
  if(kind==3)storage.state=new(&o.index)n::State{};
  if(kind==4)vp=reinterpret_cast<const n::Services*>(&storage);
  unsigned char copy[sizeof o.data];auto index=o.index;std::memcpy(copy,o.data,sizeof copy);
  check(n::initialize(storage,*vp,0x14d998,{o.data,sizeof o.data})==n::Status::InvalidStorage);check(std::memcmp(copy,o.data,sizeof copy)==0);check(std::memcmp(&index,&o.index,sizeof index)==0&&o.calls==0);
 }
 {Owner o;o.services.allocate=nullptr;check(o.run()==n::Status::InvalidService);check(o.data[0x4ec]==0&&o.data[0xe0]==0x10&&o.data[0xe1]==0x80);check(o.index.id==0&&!o.state.busy&&o.calls==0);}
 {Owner o;o.failed=true;check(o.run()==n::Status::ServiceFailure);check(o.index.id==0&&o.calls==1&&!o.state.busy);}
 {Owner o;o.zero=true;check(o.run()==n::Status::AllocationFailure);check(o.index.id==0&&o.calls==1&&!o.state.busy);}
 {Owner o;o.recurse=true;check(o.run()==n::Status::Reentrant);check(o.index.id==0x2300000&&o.calls==1&&!o.state.busy);for(auto x:o.index.bytes)check(x==0x69);check(o.data[0xf0]==0xa5);}
 {Owner o;check(o.run()==n::Status::Ok);check(o.run(0x1566dc)==n::Status::Ok);check(o.run(0x156478)==n::Status::Ok);check(o.calls==1);}
 //The original descriptor widths do not mask supplied values. Full+5dc
 //spills into neighboring PRIM bits exactly as the source64-bit OR does.
 {Owner o;std::memset(o.data+0x5dc,0xff,4);check(o.run()==n::Status::Ok);std::uint64_t value=0;std::memcpy(&value,o.data+0x130,8);check(value==(0xffffffffULL<<6|0x504ULL));}
 std::cout<<checks<<'\n';
}
