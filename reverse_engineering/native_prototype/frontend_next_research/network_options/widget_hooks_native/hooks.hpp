#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_widget_hooks {
using Word=std::uint32_t;using Id=Word;
struct Object {Id id=0;std::uint8_t*data=nullptr;std::size_t bytes=0;};
struct Display {Word width=0,height=0;};
enum class Status:Word {Ok,InvalidOwnedInput,UnknownEntry,MissingService,ServiceFailure,Reentrant};
struct State {Status status=Status::Ok;bool busy=false;};
struct Services {
 void*user=nullptr;
 bool (*packet)(void*,Word entry,Object)=nullptr;
 // Resolve a live class-table method without initializing that class. This
 // address lookup is pure; actual object/global mutation belongs to call().
 bool (*resolve)(void*,Id class_id,Word slot,Id& method)=nullptr;
 bool (*call)(void*,Id method,Object)=nullptr;
 // Invoke the real151524 list. Only its first payload word is initialized by
 // the original final hook. Payload data is transient, not retained storage.
 bool (*callbacks)(void*,Id head,Object,Word payload_word)=nullptr;
};
//14d344 Core pre,14d36c Core final,161d94 Button pre,14fc5c Composite middle.
//Packet150200 and concrete virtual methods remain required actual services.
//Display words are live globals; the packet service can change them before the
//middle hook reads them. Owner descriptors/State stay exclusive until return.
//Invalid spans/control overlap return InvalidOwnedInput without touching State;
//with valid ownership, status is sticky and same-State reentry is rejected.
Status run(State&,const Services&,Word entry,Object,const Display&) noexcept;
}
