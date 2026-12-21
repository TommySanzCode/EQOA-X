#pragma once
#include <cstdint>

// Exact bounded source geometry. Material/color ownership is separate.
namespace eqoa::network_pointer {
enum class Status : std::uint32_t { Ok, UnsupportedGeometry, InvalidOwnedInput };
struct Point { std::uint16_t x16=0,y16=0; };
struct Group {
    std::uint32_t source_offset=0,primitive=0,count=0;
    Point points[18]{};
};
struct Geometry { Group groups[21]{}; };
struct Input {
    std::int32_t x16=0,y16=0,width16=0,height16=0,bias16=0;
    std::uint32_t origin_x16=0x6c00,origin_y16=0x7200,bank=0;
};
// Source pointer settings: margins8px, edge width22px, shape1 on all corners,
// all four edge flags enabled. Output is unchanged when validation fails.
// Caller supplies owned non-overlapping objects; no heap or retained pointers.
Status generate(const Input&,Geometry&) noexcept;
}
