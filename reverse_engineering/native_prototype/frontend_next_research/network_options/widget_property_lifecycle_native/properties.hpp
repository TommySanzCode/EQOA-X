#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_property_lifecycle {
using Word=std::uint32_t;using Id=Word;
struct Object {Id id=0;std::uint8_t* data=nullptr;std::size_t bytes=0;};
struct Arguments {Word count=0;std::uint64_t value[2]{};};
enum class Status:Word {Ok,InvalidOwnedInput,UnknownEntry,MissingService,MissingMethod,ServiceFailure,Reentrant};
struct State {Status status=Status::Ok;bool busy=false;};
struct Result {std::uint64_t value=0;};
struct Services {
 void* user=nullptr;
 // Read the LIVE object's class method. This resolver has no source side
 // effects and cannot mutate borrowed/control inputs. Method0 is supported
 // only for the final optional +dc notification.
 bool (*method)(void*,Object,Word slot,Id&)=nullptr;
 // Actual virtual service for position84, size8c, bias a4, or notificationdc.
 // Only the documented argument count is meaningful; source stale registers
 // beyond those arguments are not invented native parameters. Services may
 // change live/desired/previous image bytes; owner control stays exclusive.
 bool (*invoke)(void*,Id method,Object,const Arguments&)=nullptr;
};
// Original14e7f8 Core and15662c Primitive property notification. All three
// image spans may overlap, including exact identity. Loads/stores retain source
// order. Result is published only on completion; prior effects survive failure.
// Borrowed image extent: Core >=1568, Primitive >=2320, each <=65536 bytes.
// State, Services and Result must be disjoint from each other and all images.
// Invalid ownership is returned without modifying State or any other storage;
// after that preflight, the first error is sticky. Valid same-State reentry
// latches Reentrant, and the outer owner alone releases its busy flag.
Status run(State&,const Services&,Word entry,Object live,Object desired,Object previous,Result&) noexcept;
}
