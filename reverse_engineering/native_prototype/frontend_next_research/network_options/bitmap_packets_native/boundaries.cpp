#include "packets.hpp"
#include <cstdio>
#include <cstring>
namespace n=eqoa::ntgui_bitmap_packets;
static unsigned checks;
#define CHECK(x) do{++checks;if(!(x)){std::printf("FAIL %u\n",__LINE__);return 1;}}while(0)
struct Owner {n::Storage*storage=nullptr;unsigned calls=0,mode=0;n::Object object{};n::Services*services=nullptr;
 static bool allocate(void*p,n::Word bytes,n::Word&id,std::uint8_t*){auto&o=*static_cast<Owner*>(p);++o.calls;if(bytes!=208)return false;id=o.mode==1?0:0x2300000;if(o.mode==2)return false;if(o.mode==3)n::initialize(*o.storage,*o.services,0x15de6c,o.object);return true;}
};
int main(){
 eqoa::ntgui_packets::Index index;eqoa::ntgui_packets::State state; n::Storage storage{&index,&state};std::uint8_t image[0xec0]{};const n::Object object{image,sizeof image};Owner owner{&storage,0,0,object,nullptr};n::Services services{&owner,Owner::allocate};owner.services=&services;
 auto reset=[&](unsigned mode=0){index={};state={};owner.mode=mode;owner.calls=0;std::memset(image,0,sizeof image);};
 reset();CHECK(n::initialize(storage,services,0x15da3c,object)==n::Status::Ok&&owner.calls==0&&!state.busy);
 reset();CHECK(n::initialize(storage,services,1,object)==n::Status::UnsupportedEntry&&!owner.calls);
 reset();CHECK(n::initialize(storage,services,0x15da64,{image,sizeof image-1})==n::Status::InvalidObject&&!owner.calls);
 reset();state.context=2;CHECK(n::initialize(storage,services,0x15da64,object)==n::Status::UnsupportedContext&&!owner.calls);
 reset();n::Word invalid=0x40000001;std::memcpy(image+0xe78,&invalid,4);CHECK(n::initialize(storage,services,0x15da64,object)==n::Status::UnsupportedContext&&!owner.calls);
 reset();auto missing=services;missing.allocate=nullptr;CHECK(n::initialize(storage,missing,0x15da64,object)==n::Status::InvalidService&&!owner.calls&&!state.busy);
 reset(1);CHECK(n::initialize(storage,services,0x15da64,object)==n::Status::AllocationFailure&&owner.calls==1&&!index.id&&!state.busy);
 reset(2);CHECK(n::initialize(storage,services,0x15da64,object)==n::Status::ServiceFailure&&owner.calls==1&&!state.busy);
 reset(3);CHECK(n::initialize(storage,services,0x15da64,object)==n::Status::Reentrant&&owner.calls==1&&!state.busy);
 reset();CHECK(n::initialize(storage,services,0x15da64,object)==n::Status::Ok&&owner.calls==1);CHECK(n::initialize(storage,services,0x15de6c,object)==n::Status::Ok&&owner.calls==1);
 reset();index.id=1;CHECK(n::initialize(storage,services,0x15da64,object)==n::Status::InvalidIndex&&!owner.calls);
 std::printf("%u bitmap packet native boundary assertions passed\n",checks);return 0;
}
