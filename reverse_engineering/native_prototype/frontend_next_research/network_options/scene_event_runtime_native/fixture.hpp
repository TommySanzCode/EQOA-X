#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_scene_events {
// Explicitly authored direct event/clock sequence on an actual constructed
//73-widget scene. This does not stand in for a pad, root pump or drawn menu.
unsigned fixture(const std::uint8_t*font,std::size_t font_bytes,const std::uint8_t*resources,std::size_t resource_bytes,const std::uint8_t*ellipsis,std::size_t ellipsis_bytes,const std::uint8_t*icons,std::size_t icons_bytes,std::uint8_t*output,std::size_t capacity,std::size_t&written) noexcept;
}
