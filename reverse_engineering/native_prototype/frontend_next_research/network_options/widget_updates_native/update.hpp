#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_widget_updates {
using Word=std::uint32_t;using Id=Word;
struct Object {Id id=0;std::uint8_t*data=nullptr;std::size_t bytes=0;};
struct Display {Word width=0,height=0;};
enum class Status:Word {Ok,InvalidOwnership,UnknownEntry,UnsupportedBank,MissingService,ServiceFailure,Reentrant};
struct State {Status status=Status::Ok;Word failed_at=0,completed_services=0;bool busy=false;};
struct Services {
 void*user=nullptr;
 // Live inherited class metadata; read-only resolver, class1c28b0 +80 for
 // Composite14fddc. A method is not guessed from the object's derived class.
 bool(*method)(void*,Id klass,Word slot,Word&target)=nullptr;
 // Real14cba8 position wrapper or an overridden inherited method. May change
 // image/Display values but not descriptors, controls or service pointers.
 bool(*invoke)(void*,Word entry,Id object,const Word*args,std::size_t count)=nullptr;
};
// Core14d6f0 and its exact color/geometry/flag helpers; Composite14fddc,
//150634/15065c/1506bc context preparation. Original bank0/1 storage. No packet
// submission, rendering, time or allocation. Complete effects survive failure.
// Inputs/controls are disjoint; callback mutation is observed at source reads.
// Unsupported banks stop at the first affected helper, after prior effects.
Status run(State&,const Services&,Word entry,Object,Display&) noexcept;
}
