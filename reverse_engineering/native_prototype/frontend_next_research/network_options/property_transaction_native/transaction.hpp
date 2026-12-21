#pragma once
#include "../widget_properties_native/properties.hpp"
namespace eqoa::ntgui_property_transaction {
using Word=std::uint32_t;using Id=Word;using Property=ntgui_properties::Property;
struct Object {Id id=0;std::uint8_t*data=nullptr;std::size_t bytes=0;};
enum class Status:Word {Ok,InvalidInput,MissingService,ServiceFailure,InvalidAllocation,InvalidClass,MissingMethod,Reentrant};
struct State {Status status=Status::Ok;Word failed_at=0;bool busy=false,allocation_live=false,release_attempted=false;Object allocation{};};
struct Result {std::uint64_t value=0;};
struct Services {
 void*user=nullptr;
 // Original live class metadata reads. The resolver is observational only.
 bool(*method)(void*,Id class_id,Word slot,Word&)=nullptr;
 // Retained allocation: zero ID is the original ordinary allocation failure.
 // Success initializes only the returned backing; it cannot alias live input,
 // properties, borrowed color spans or controls. False reports no completion.
 bool(*allocate)(void*,Word bytes,Object&)=nullptr;
 bool(*allocation_error)(void*,Word message)=nullptr;
 // Original14b6d0 operates on the desired copy with the live class ID.
 bool(*apply)(void*,Id class_id,Object,const Property*,std::size_t)=nullptr;
 bool(*notify)(void*,Id method,Object live,Object desired,Object previous,const Property*,std::size_t,std::uint64_t&source_result)=nullptr;
 // On true the owned allocation has been released; on false it remains live.
 bool(*release)(void*,Object)=nullptr;
};
// Original14c93c ordering: allocate aligned two-image span, copy twice, apply
// requests, invoke live+c8, release. Class sizes are reread at source points.
// State/Services/Result/property descriptors and live image must be disjoint.
// Notifications may change all three images. No source result is published on
// native failure; completed stores and the live temporary allocation are kept.
// Explicit owner teardown is required for a stopped live allocation; it must
// never be treated as having reached the original release call.
Status update(State&,const Services&,Object,const Property*,std::size_t,Result&) noexcept;
// Native owner teardown, distinct from reaching the original release call.
// Retains the first status/location and publishes no result. Retry only while
// allocation_live remains true; release_attempted still describes original flow.
Status teardown(State&,const Services&) noexcept;
}
