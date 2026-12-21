#pragma once
#include "../widget_packets_native/packets.hpp"
namespace eqoa::ntgui_extended_packets {
using namespace eqoa::ntgui_packets;
// Actual 502f10/502f14 words. No positivity or display-mode inference is made.
struct Display {Word width,height;};
// Composite150200 requires >=0x810 bytes; Pane166e78/1669b0 requires
// >=0x5ee8 bytes, including the live material word at+5ee4.
// The descriptor Index/State and resource contract are shared with the frozen
// Core/Primitive owner. Services may not mutate any borrowed object/control.
Status initialize(Storage&,const Services&,Word entry,Object,Display) noexcept;
}
