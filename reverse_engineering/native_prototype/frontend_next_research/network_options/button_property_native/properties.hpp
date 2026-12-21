#pragma once
#include "../widget_property_lifecycle_native/properties.hpp"
#include "../widget_properties_native/properties.hpp"
namespace eqoa::ntgui_button_property {
using Word=std::uint32_t;using Object=ntgui_property_lifecycle::Object;using Property=ntgui_properties::Property;
enum class Status:Word {Ok,InvalidOwnedInput,MissingService,UnsupportedParent,ServiceFailure,Reentrant,MissingCallerStack,RequestOverflow};
struct State {Status status=Status::Ok;Word failed_at=0,pane_count=0,label_count=0,missing_slot=0;std::uint64_t label_known=0;bool busy=false;Property pane[64]{},label[64]{};};
struct Result {std::uint64_t value=0;};
struct CallerStack {const Property* label=nullptr;Word count=0;std::uint64_t known=0;};
struct Services {
 void* user=nullptr;Word parent_method=0;
 bool(*parent)(void*,Object,Object,Object,std::uint64_t&)=nullptr;
 bool(*invoke)(void*,Word entry,Word object)=nullptr;
 bool(*properties)(void*,Word object,const Property*,std::size_t)=nullptr;
};
// Original1623f0. Optional caller stack records describe actual pre-existing
// label slots. Without evidence for such slots, an unwritten delivered prefix
// stops at MissingCallerStack instead of compacting/zeroing the original queue.
// State owns both arrays (keep it off the Xbox stack). Images may overlap;
// controls and optional caller records must be disjoint from mutable State.
Status notify(State&,const Services&,Object live,Object desired,Object previous,Result&,CallerStack={}) noexcept;
}
