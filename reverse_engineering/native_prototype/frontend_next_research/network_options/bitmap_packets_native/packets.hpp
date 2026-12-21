#pragma once
#include "../widget_packets_native/packets.hpp"
namespace eqoa::ntgui_bitmap_packets {
using Word=ntgui_packets::Word;using Object=ntgui_packets::Object;using Storage=ntgui_packets::Storage;using Services=ntgui_packets::Services;using Status=ntgui_packets::Status;
// Original SimpleBmp construction and upload/draw-bank packet state. Resources
// remain borrowed source identities; this prepares bytes, never submits GPU work.
// Entries:15da3c,15da64,15ec5c,15de6c,15e1bc,15e2cc,15e3ec,15e030,15e110.
//15daa8 is callback-list destruction, not a packet initializer; it is separate.
Status initialize(Storage&,const Services&,Word entry,Object) noexcept;
}
