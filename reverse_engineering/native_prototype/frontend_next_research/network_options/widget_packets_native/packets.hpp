#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_packets {
using Word=std::uint32_t;using Id=Word;
struct Object {std::uint8_t* data=nullptr;std::size_t bytes=0;};
struct Index {Id id=0;std::uint8_t bytes[208]{};};
enum class Status:Word {Ok,InvalidStorage,InvalidObject,UnsupportedEntry,UnsupportedContext,InvalidIndex,InvalidService,AllocationFailure,ServiceFailure,Reentrant};
struct State {Status status=Status::Ok;bool busy=false;Word context=0;};
struct Storage {Index* index=nullptr;State* state=nullptr;};
struct Services {
 void* user=nullptr;
 //Real208-byte allocation. The result is its retained opaque ID. Initialize
 //the provided borrowed backing with its actual initial allocator bytes.
 //Zero is original allocation failure; no success is invented.
 bool (*allocate)(void*,Word bytes,Id& result,std::uint8_t* backing)=nullptr;
};
//Shared index ownership lasts across every widget, like original5036f8.
//Context0/1 corresponds to original5036fc. Resource services cannot reenter,
//mutate object/control fields or descriptor shape; successful resource effects
//are retained on a sticky native error. Packets are prepared bytes, not submitted
//GPU work. The caller retains the index allocation and object storage.
Status initialize(Storage&,const Services&,Word entry,Object) noexcept;
//Supported entry points:14d998 Core packet banks,1566dc Primitive banks,
//156478 Primitive middle (banks plus actual interpolation/color state).
}
