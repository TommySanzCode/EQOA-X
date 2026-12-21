#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_label_paint {
using Word=std::uint32_t;using Id=Word;
struct Object {Id id=0;std::uint8_t*data=nullptr;std::size_t bytes=0;};
enum class Status:Word {Ok,InvalidOwnership,UnknownEntry,MissingService,ServiceFailure,Reentrant};
struct State {Status status=Status::Ok;Word failed_at=0,completed_services=0;bool busy=false;};
struct Scratch {std::uint8_t colors[16]{};};
struct Services {
 void*user=nullptr;
 // Synchronous borrowed original1529ac colors. No retention or scratch/control
 // mutation; may change the original object and initialized class table.
 bool(*color)(void*,const std::uint8_t*,std::size_t)=nullptr;
 // Read-only live class lookup. Resolves after color submission, as in source.
 bool(*method)(void*,Id klass,Word slot,Word&entry)=nullptr;
 // Actual inherited paint or limited/unlimited text owner. May change object
 // or live class bytes. A missing implementation must fail, never fake success.
 bool(*invoke)(void*,Word entry,Id object)=nullptr;
};
// Original154590 and alternate154660 outer paint ordering. Emits no glyphs or
// packets itself. The text owner is selected from live+9d0 after inherited draw.
Status run(State&,Scratch&,const Services&,Word entry,Object) noexcept;
}
