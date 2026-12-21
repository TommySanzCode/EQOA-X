#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_scene_bitmap {
// One real retained scene, with platform pointers excluded from observation.
// Storage is allocated after entry, released on return, and never supplies
// successful services for unrecovered original methods.
unsigned complete_fixture(const std::uint8_t* font,std::size_t font_bytes,const std::uint8_t* resources,std::size_t resource_bytes,const std::uint8_t* ellipsis,std::size_t ellipsis_bytes,const std::uint8_t* icons,std::size_t icons_bytes,std::uint8_t* output,std::size_t capacity,std::size_t& written) noexcept;
}
