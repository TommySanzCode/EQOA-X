#pragma once
#include "../live_geometry_native/geometry.hpp"
namespace eqoa::ntgui_core_events {
using Word=std::uint32_t;using Value=std::uint64_t;using Id=Word;
using Region=ntgui_live_geometry::Region;using World=ntgui_live_geometry::World;
enum class Status:Word {Ok,InvalidOwnership,UnknownEntry,UnmappedField,MissingService,ServiceFailure,Reentrant,OriginalDivideByZero};
struct State {Status status=Status::Ok;Word failed_at=0,completed_services=0;bool busy=false;};
struct Result {Value value=0;};
struct Services {
 void*user=nullptr;
 // Actual14cfe4 lookup,14efd0 cancellation,14ef48 scheduling, live hit
 // method, or non-Core inherited Primitive event method. Arguments exclude
 // the object; original lw sign extension and lwu zero extension are retained.
 // The result is an original register value, separate from native success.
 bool(*invoke)(void*,Word entry,Value object,const Value*args,std::size_t count,Value&result)=nullptr;
 // Actual151524 callbacks. Only initialized original payload words are
 // supplied (1,3 or4); no unused source stack bytes are invented.
 bool(*callbacks)(void*,Id head,Id object,const Word*payload,std::size_t count)=nullptr;
};
// Original14e434 Core event and162960 Button event. The Button parent is
// resolved live from initialized Primitive+bc at1c42c4. Core is executed
// internally when selected; other methods require an actual executed service.
// Object/event may overlap in the same canonical regions. Services can mutate
// those bytes; subsequent source loads stay live. Region/control descriptors
// and caller State/Result/Services must be disjoint and remain fixed.
// First failure sticks, preserving earlier stores/calls and withholding result.
// Same-state reentry is rejected. This is not a timer/callback/device owner.
Status run(State&,const World&,const Services&,Word entry,Id object,Id event,Value x,Value y,Result&) noexcept;
}
