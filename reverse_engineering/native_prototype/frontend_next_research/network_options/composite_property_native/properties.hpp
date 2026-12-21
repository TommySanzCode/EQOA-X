#pragma once
#include "../widget_property_lifecycle_native/properties.hpp"
namespace eqoa::ntgui_composite_property {
using Word=std::uint32_t;using Id=Word;using Object=ntgui_property_lifecycle::Object;using Arguments=ntgui_property_lifecycle::Arguments;
enum class Status:Word {Ok,InvalidOwnedInput,MissingService,MissingMethod,UnsupportedBase,ServiceFailure,CoreFailure,Reentrant};
struct State {Status status=Status::Ok;Word failed_at=0,core_status=0;bool busy=false;};
struct Result {std::uint64_t value=0;};
struct Services {
 void*user=nullptr;
 // Read from the initialized original Core class+c8 by the owner. Only the
 // recovered14e7f8 implementation is available; alternate methods fail closed.
 Word core_method=0;
 bool(*method)(void*,Object,Word slot,Id&)=nullptr;
 bool(*invoke)(void*,Id,Object,const Arguments&)=nullptr;
};
// Original14fe0c, including the real frozen Core notification. The three
// >=0x870, <=65536-byte images may overlap. Services may mutate their live
// bytes; method descriptors/control ownership stays exclusive. Every later
// comparison, class-method resolution and86c load uses the then-current image.
// Propagation150ad0 and recursive notification15018c remain executed services.
// No result is published after a missing service/failure/reentry; prior stores
// survive and the first error sticks. Controls must be disjoint from all images.
Status notify(State&,const Services&,Object live,Object desired,Object previous,Result&) noexcept;
}
