#include "packets.hpp"
#include <cstring>
namespace n=eqoa::ntgui_bitmap_packets;
struct Harness {
 eqoa::ntgui_packets::Index index;eqoa::ntgui_packets::State state;n::Storage storage{&index,&state};n::Services services{this,allocate};bool fail=false;unsigned calls=0;
 static bool allocate(void*p,n::Word bytes,n::Word&id,std::uint8_t*){auto&o=*static_cast<Harness*>(p);++o.calls;if(bytes!=208)return false;id=o.fail?0:0x2300000;return true;}
}static owner;
extern "C" __declspec(dllexport) void reset_packet(unsigned context,unsigned poison,unsigned fail){owner.index.id=0;std::memset(owner.index.bytes,int(poison),208);owner.state={n::Status::Ok,false,context};owner.fail=fail!=0;owner.calls=0;}
extern "C" __declspec(dllexport) void packet_context(unsigned context){owner.state.context=context;}
extern "C" __declspec(dllexport) unsigned native_packet(unsigned entry,const unsigned char*input,unsigned char*output){alignas(16)unsigned char object[0xec0];std::memcpy(object,input,sizeof object);const auto status=n::initialize(owner.storage,owner.services,entry,{object,sizeof object});std::memcpy(output,object,sizeof object);std::memcpy(output+sizeof object,owner.index.bytes,208);const unsigned tail[]={unsigned(status),owner.index.id,owner.calls};std::memcpy(output+sizeof object+208,tail,sizeof tail);return unsigned(status);}
