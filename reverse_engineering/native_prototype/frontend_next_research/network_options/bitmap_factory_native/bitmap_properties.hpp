#pragma once
#include "../widget_properties_native/properties.hpp"
namespace eqoa::ntgui_bitmap_factory_properties {
using Status=ntgui_properties::Status;using Object=ntgui_properties::Object;using Property=ntgui_properties::Property;
std::uint32_t object_bytes(std::uint32_t) noexcept;
Status defaults(Object,std::uint32_t,bool chain=true) noexcept;
Status apply(Object,std::uint32_t,const Property*,std::size_t,bool chain=true) noexcept;
}
