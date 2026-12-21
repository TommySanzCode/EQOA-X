#pragma once
#include "pointer.hpp"
#include "../pane_raster_native/pane.hpp"

namespace eqoa::network_pointer {
using Color=network_pane::Color;
using Context=network_pane::Context;
using Target=network_pane::Target;
using Result=network_pane::Result;
struct Palette {
    Color primary[4]{{{200,255,255,64}},{{200,255,255,64}},{{200,255,255,64}},{{200,255,255,64}}};
    Color border[4]{{{20,128,255,0}},{{20,128,255,32}},{{20,128,255,64}},{{20,128,255,8}}};
    std::uint32_t opacity=255,mode=0;
};
struct Colors { Color groups[21][18]{}; };
// The original initial pointer's mode0, primary and border palette words.
// Borrowed geometry must have the generated topology and dimensions. Colors
// are unchanged on unsupported inputs or overlap with any borrowed object.
Status paint(const Input&,const Geometry&,const Palette&,Colors&) noexcept;
// Original source fan/strip order plus the frozen pane's model-derived CPU
// coverage/shading. Context admits only the original enabled-blend PSMCT32
// material; this is not GS pixel parity or a complete widget draw scheduler.
Result draw(const Geometry&,const Colors&,const Context&,const Target&) noexcept;
}
