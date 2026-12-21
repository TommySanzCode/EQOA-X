#pragma once
#include <cstdint>

namespace eqoa::ntgui_context {
// Integer12.4 source fields. Opacity belongs to the explicit setter traversal;
// it is copied unchanged, and is not multiplied here by a parent's value.
struct Point { std::int32_t x=0,y=0; };
struct Rectangle { std::int32_t left=0,top=0,right=0,bottom=0; };
struct Geometry { std::int32_t x=0,y=0,width=0,height=0,bias=0; };
struct Parent { Point translation{};Rectangle clip{}; };
struct Derived { Point translation{};Rectangle clip{};std::uint32_t visible=0; };
struct Packet {
 std::uint32_t origin_x=0,origin_y=0;
 std::uint64_t initial_scissor=0;
 std::uint32_t active_origin_y=0;
 std::uint64_t active_scissor=0;
};
enum class Status : std::uint32_t { Ok, UnsupportedDisplay };
// Original150930+150900, including wrapped adds and rectangle normalization.
Derived derive(const Geometry&,const Parent&) noexcept;
// Original14e2d0 after the parent's position callback has returned. No parent
// gives(0,0); a missing non-root callback deliberately preserves the output.
void absolute_position(const Geometry&,bool has_parent,bool has_callback,
                       Point parent_position,Point& output) noexcept;
// Original15065c+1506bc+1507ec scalar register fields. Borrowed output is
// untouched for unsupported display state. Caller supplies actual field/bank
// scheduling and inherited packet's reserved bits; no draw/queue is invented.
Status packet(const Derived&,std::int32_t display_width,std::int32_t display_height,
              std::uint32_t field,std::uint64_t old_scissor,Packet& output) noexcept;
}
