#pragma once
#include "../live_geometry_native/geometry.hpp"
namespace eqoa::ntgui_root_frame {
using Word=std::uint32_t;using Id=Word;using Region=ntgui_live_geometry::Region;using World=ntgui_live_geometry::World;
enum class Status:Word {Ok,InvalidOwnership,UnknownEntry,UnmappedField,MissingService,ServiceFailure,Reentrant,TraversalLimit,UnsupportedBank};
struct State {Status status=Status::Ok;Word failed_at=0,completed_services=0;bool busy=false;};
struct Services {
 void*user=nullptr;
 // Real14f668 event pump,171828 packet submission,11b728 node release,
 //14b628 destruction (one extra argument, owning root), or inherited Shell
 // draw method loaded from actual mapped1c2d7c/1c2d80. Services can mutate
 // mapped bytes but cannot change owner/region/service descriptors or state.
 bool(*invoke)(void*,Word entry,Id object,const Word*args,std::size_t count)=nullptr;
 // Real151524 list invocation with the exact three known event4 words.
 // No successful callback execution or unused original stack bytes are made up.
 bool(*callbacks)(void*,Id head,Id object,const Word(&payload)[3])=nullptr;
};
// Original14f3d0/14f4c4 root drawing wrappers and14f5b4 deferred-delete list.
// Actual canonical regions are borrowed; no shadow queue/tree. Event pumping,
// drawing, packet submission and destruction must be supplied by real owners.
// Native first errors retain effects and reject replay/reentry. List traversal
// is bounded256 steps. Bank0/1 is checked only at an affected packet access.
Status run(State&,const World&,const Services&,Word entry,Id root) noexcept;
}
