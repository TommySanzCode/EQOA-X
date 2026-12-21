#include "packets.hpp"
#include <cstring>
#include <iostream>
#include <new>
#include <stdexcept>
namespace n=eqoa::ntgui_packets;namespace x=eqoa::ntgui_extended_packets;
unsigned checks=0;
void check_impl(bool v,unsigned line){++checks;if(!v)throw std::runtime_error("extended packet boundary "+std::to_string(checks)+" line "+std::to_string(line));}
#define check(value) check_impl((value),__LINE__)
struct Owner {
 alignas(16)unsigned char data[0x5f00];n::Index index{};n::State state{};n::Storage storage{&index,&state};n::Services services{this,allocate};unsigned calls=0,recurse=0;bool zero=false,failed=false;
 Owner(){std::memset(data,0xa5,sizeof data);std::memset(data+0x4ec,0,4);std::memset(index.bytes,0x69,208);}
 static bool allocate(void*p,n::Word bytes,n::Id&id,unsigned char*backing){auto&o=*static_cast<Owner*>(p);++o.calls;check(bytes==208&&backing==o.index.bytes);id=o.zero?0:0x2300000;if(o.recurse==1)x::initialize(o.storage,o.services,0x150200,{o.data,sizeof o.data},{640,448});if(o.recurse==2)n::initialize(o.storage,o.services,0x14d998,{o.data,sizeof o.data});return !o.failed;}
 n::Status run(unsigned entry=0x150200,std::size_t bytes=0x5f00){return x::initialize(storage,services,entry,{data,bytes},{640,448});}
};
int main(){
 {Owner o;auto s=o.storage;s.index=nullptr;check(x::initialize(s,o.services,0x150200,{o.data,sizeof o.data},{640,448})==n::Status::InvalidStorage);check(o.state.status==n::Status::Ok&&o.calls==0);}
 {Owner o;auto s=o.storage;s.state=nullptr;check(x::initialize(s,o.services,0x150200,{o.data,sizeof o.data},{640,448})==n::Status::InvalidStorage);check(o.calls==0);}
 for(unsigned kind=0;kind<5;++kind){Owner o;unsigned char copy[sizeof o.data];std::memcpy(copy,o.data,sizeof copy);n::Status expect;
  if(kind==0){expect=n::Status::UnsupportedEntry;check(o.run(0x1234)==expect);}else if(kind==1){expect=n::Status::InvalidObject;check(o.run(0x150200,0x80f)==expect);}else if(kind==2){expect=n::Status::UnsupportedContext;o.state.context=2;check(o.run()==expect);}else if(kind==3){expect=n::Status::InvalidObject;o.data[0x4ec]=2;copy[0x4ec]=2;check(o.run()==expect);}else{expect=n::Status::InvalidObject;check(o.run(0x166e78,0x5ee7)==expect);}
  check(std::memcmp(copy,o.data,sizeof copy)==0&&o.calls==0);check(o.run()==expect);
 }
 {Owner o;o.index.id=1;unsigned char copy[sizeof o.data];std::memcpy(copy,o.data,sizeof copy);check(o.run()==n::Status::InvalidIndex);check(std::memcmp(copy,o.data,sizeof copy)==0&&o.calls==0);}
 for(unsigned kind=0;kind<5;++kind){Owner o;n::Storage storage=o.storage;n::Services services=o.services;const n::Services*vp=&services;
  if(kind==0)storage.index=new(o.data)n::Index{};
  if(kind==1)storage.state=new(o.data)n::State{};
  if(kind==2)vp=new(o.data)n::Services{};
  if(kind==3)storage.state=new(&o.index)n::State{};
  if(kind==4)vp=reinterpret_cast<const n::Services*>(&storage);
  unsigned char copy[sizeof o.data];auto index=o.index;std::memcpy(copy,o.data,sizeof copy);
  check(x::initialize(storage,*vp,0x166e78,{o.data,sizeof o.data},{640,448})==n::Status::InvalidStorage);check(std::memcmp(copy,o.data,sizeof copy)==0);check(std::memcmp(&index,&o.index,sizeof index)==0&&o.calls==0);
 }
 for(auto entry:{0x150200U,0x166e78U,0x1669b0U}){
  const unsigned tag=entry==0x150200?0x640:0x920,count=entry==0x150200?2:0x21;
  {Owner o;o.services.allocate=nullptr;check(o.run(entry)==n::Status::InvalidService);check(o.data[tag]==count&&o.data[tag+1]==0x80);check(o.data[tag+16]==0xa5);check((o.data[0x4d0]==0)==(entry==0x1669b0));check(o.index.id==0&&!o.state.busy&&o.calls==0);}
  {Owner o;o.failed=true;check(o.run(entry)==n::Status::ServiceFailure);check(o.index.id==0&&o.calls==1&&!o.state.busy);}
  {Owner o;o.zero=true;check(o.run(entry)==n::Status::AllocationFailure);check(o.index.id==0&&o.calls==1&&!o.state.busy);}
  for(unsigned mode:{1U,2U}){Owner o;o.recurse=mode;check(o.run(entry)==n::Status::Reentrant);check(o.index.id==0x2300000&&o.calls==1&&!o.state.busy);for(auto b:o.index.bytes)check(b==0x69);check(o.data[tag+16]==0xa5);}
 }
 // Same busy owner across the basic producer and extended producer.
 {Owner o;o.recurse=1;check(n::initialize(o.storage,o.services,0x14d998,{o.data,sizeof o.data})==n::Status::Reentrant);check(o.index.id==0x2300000&&o.calls==1&&!o.state.busy);}
 {Owner o;check(o.run()==n::Status::Ok);check(n::initialize(o.storage,o.services,0x14d998,{o.data,sizeof o.data})==n::Status::Ok);check(o.run(0x166e78)==n::Status::Ok);check(o.run(0x1669b0)==n::Status::Ok);check(o.calls==1);}
 // Minimum borrowed spans accept exact ending and preserve the later canary.
 for(auto entry:{0x150200U,0x166e78U,0x1669b0U}){Owner o;const unsigned size=entry==0x150200?0x810:0x5ee8;check(o.run(entry,size)==n::Status::Ok);for(unsigned i=size;i<sizeof o.data;++i)check(o.data[i]==0xa5);}
 // Pane never consumes the bank selector; full words here are admitted.
 {Owner o;std::memset(o.data+0x4ec,0xff,4);check(o.run(0x166e78)==n::Status::Ok);check(o.data[0x4ec]==0xff);}
 // Original descriptor widths do not mask either material argument.
 {Owner o;std::memset(o.data+0x5dc,0xff,4);std::memset(o.data+0x5ee4,0xff,4);check(o.run(0x166e78)==n::Status::Ok);std::uint64_t a=0,b=0;std::memcpy(&a,o.data+0x970,8);std::memcpy(&b,o.data+0x1ab0,8);check(a==(0xffffffffULL<<6|0xdULL));check(b==(0xffffffffULL<<6|0xcULL));}
 // Descriptor holes retain allocation bytes; a populated-index mutation is
 // rejected before either producer can consume it or alter any packet.
 {Owner o;check(o.run()==n::Status::Ok);o.index.bytes[0]^=1;unsigned char copy[sizeof o.data];std::memcpy(copy,o.data,sizeof copy);check(o.run(0x166e78)==n::Status::InvalidIndex);check(std::memcmp(copy,o.data,sizeof copy)==0&&o.calls==1);}
 std::cout<<checks<<'\n';
}
