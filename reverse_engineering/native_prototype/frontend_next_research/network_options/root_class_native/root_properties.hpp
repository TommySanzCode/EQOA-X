#pragma once
#include "../widget_properties_native/properties.hpp"
namespace eqoa::ntgui_root_properties {
using namespace ntgui_properties;
Status defaults(Object,std::uint32_t,bool chain=true) noexcept;
Status apply(Object,std::uint32_t,const Property*,std::size_t,bool chain=true) noexcept;
}
