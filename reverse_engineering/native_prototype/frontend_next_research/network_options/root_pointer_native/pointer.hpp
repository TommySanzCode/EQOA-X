#pragma once
#include "../widget_hierarchy_native/hierarchy.hpp"
namespace eqoa::ntgui_pointer {
using Word=std::uint32_t;using Queue=ntgui_hierarchy::Queue;
enum class Status:Word {Ok,InvalidStorage};
struct State {
 Word x=0,y=0,width=0,height=0,previous_buttons=0,previous_wheel=0;
 Word dx=0,dy=0,wheel=0,buttons=0,queue_buttons=0,queue_wheel=0;
};
struct Packet {Word dx=0,dy=0,wheel=0,buttons=0;};
// Original14f578: wrapped accumulated deltas and replacement held mask.
void accumulate(State&,Packet) noexcept;
// Original14f7ac and concrete finite-FIFO producers. The same borrowed Queue
// is consumed by widget_hierarchy_native. Exclusive synchronous ownership;
// no timers, device polling or widget dispatch occur inside this operation.
// All record words not written by the original producer retain prior bytes.
// Invalid queue indices/count or overlapping state/queue leave both unchanged.
Status produce(State&,Queue&,Word clock) noexcept;
}
