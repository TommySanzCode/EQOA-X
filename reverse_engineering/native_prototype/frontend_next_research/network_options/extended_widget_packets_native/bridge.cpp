#include "packets.hpp"
#include <cstring>
namespace n=eqoa::ntgui_packets;namespace x=eqoa::ntgui_extended_packets;
struct Harness {
 n::Index index;n::State state;n::Storage storage{&index,&state};n::Services services{this,allocate};bool fail=false;unsigned calls=0;
 alignas(16)unsigned char object[0x5f00];
 static bool allocate(void*p,n::Word bytes,n::Id&id,std::uint8_t*){auto&o=*static_cast<Harness*>(p);++o.calls;if(bytes!=208)return false;id=o.fail?0:0x2300000;return true;}
}static owner;
extern "C" __declspec(dllexport) void reset_packet(unsigned context,unsigned poison,unsigned fail){owner.index.id=0;std::memset(owner.index.bytes,int(poison),208);owner.state={n::Status::Ok,false,context};owner.fail=fail!=0;owner.calls=0;}
extern "C" __declspec(dllexport) void packet_context(unsigned context){owner.state.context=context;}
extern "C" __declspec(dllexport) unsigned native_packet(unsigned entry,const unsigned char*input,unsigned char*output,unsigned width,unsigned height){
 std::memcpy(owner.object,input,sizeof owner.object);
 auto status=(entry==0x14d998||entry==0x1566dc||entry==0x156478)?n::initialize(owner.storage,owner.services,entry,{owner.object,sizeof owner.object}):x::initialize(owner.storage,owner.services,entry,{owner.object,sizeof owner.object},{width,height});
 std::memcpy(output,owner.object,sizeof owner.object);std::memcpy(output+sizeof owner.object,owner.index.bytes,208);unsigned tail[]={unsigned(status),owner.index.id,owner.calls};std::memcpy(output+sizeof owner.object+208,tail,sizeof tail);return unsigned(status);
}
