#pragma once
#include "bitmap_properties.hpp"
namespace eqoa::ntgui_bitmap_root_properties {
using namespace ntgui_bitmap_factory_properties;
Status defaults(Object,std::uint32_t,bool chain=true) noexcept;
Status apply(Object,std::uint32_t,const Property*,std::size_t,bool chain=true) noexcept;
}
