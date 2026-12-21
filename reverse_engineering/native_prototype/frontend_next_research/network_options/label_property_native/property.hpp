#pragma once
#include "../label_lifecycle_native/label.hpp"
namespace eqoa::ntgui_label_property {
using Word=ntgui_label::Word;using Id=ntgui_label::Id;using Object=ntgui_label::Object;using String=ntgui_label::String;
using Status=ntgui_label::Status;using State=ntgui_label::State;
struct Services {
 void* user=nullptr;
 bool (*inherited)(void*,Object current,Object desired,Object previous,std::uint64_t& result)=nullptr;
 const ntgui_label::Services* resources=nullptr;
};
// Original1547b4, after the actual inherited15662c service. Images may alias
// one another; all reads following services remain live. Owner descriptors,
// result and State must remain distinct from those images and resource data.
// Failure keeps the source side-effect prefix but does not publish result.
Status update(State&,const Services&,Object current,Object desired,Object previous,std::uint64_t& result) noexcept;
}
