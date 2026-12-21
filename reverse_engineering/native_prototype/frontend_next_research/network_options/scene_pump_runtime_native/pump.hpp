#pragma once
#include "../root_pointer_native/pointer.hpp"
#include "../live_geometry_native/geometry.hpp"
namespace eqoa::ntgui_scene_pump {
using Word=std::uint32_t;using Value=std::uint64_t;using Id=Word;
using World=ntgui_live_geometry::World;using Region=ntgui_live_geometry::Region;
enum class Status:Word {Ok,InvalidOwnership,InvalidRoot,UnmappedField,InvalidQueue,MissingService,ServiceFailure,GeometryFailure,Reentrant,BudgetExceeded,DepthExceeded};
struct State {Status status=Status::Ok;Word failed_at=0,popped=0,budget=0,depth=0;bool busy=false;ntgui_pointer::State pointer{};ntgui_pointer::Queue scratch{};};
struct Services {
 void*user=nullptr;
 bool(*timers)(void*,Id root)=nullptr;
 // Real Core/Button methods, hit, redraw, optional overridden Composite event.
 bool(*invoke)(void*,Word entry,Id object,const Value*args,std::size_t count,Value&result)=nullptr;
 // Original151524 for enter/leave: payload is literally zero, not a made-up
 // known stack packet. The callback owner must preserve that distinction.
 bool(*callbacks)(void*,Id head,Id widget,Value payload)=nullptr;
 // Actual151110 leaf route. No successful leaf result is supplied when absent.
 bool(*leaf)(void*,Id parent,Id widget,Id record,Value x,Value y,bool capture,Value&result,Word&hit)=nullptr;
};
// Original14f668 plus canonical150d78 traversal/focus. Pointer production uses
// exclusive scratch only within its service-free synchronous phase, committing
// all actual bytes before timers. Every subsequent queue/tree load is direct;
// callbacks can replace links, focus, queued records and the popped slot.
// A literal disabled root skips FIFO consumption after pointer/timer work.
Status pump(State&,const World&,const Services&,Id root) noexcept;
}
