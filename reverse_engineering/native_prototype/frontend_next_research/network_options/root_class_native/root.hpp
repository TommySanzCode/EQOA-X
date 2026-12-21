#pragma once
#include "../live_geometry_native/geometry.hpp"
#include "../widget_packets_native/packets.hpp"
namespace eqoa::ntgui_root {
using Word=std::uint32_t;using Id=Word;
using Region=ntgui_live_geometry::Region;using World=ntgui_live_geometry::World;
enum class Status:Word {Ok,InvalidOwnership,UnsupportedEntry,UnmappedField,InvalidIndex,GeometryFailure,MissingService,ServiceFailure,Reentrant};
struct State {Status status=Status::Ok;Word failed_at=0,geometry_status=0;bool busy=false;};
struct Services {
 void* user=nullptr;
 // Original151464 callback-list release. Completion is distinct from a
 // logical value; failure retains the exact prefix and uncleared live head.
 // May mutate region images, but never region/control descriptors or index.
 bool (*release_list)(void*,Id head)=nullptr;
};
// Source entries:14f314 pre;14f33c middle;14f3b4 destructor;14f934 packets;
// 151584 queue reset (object is queue address);151f5c root focus reset.
// Middle calls real frozen root/class lookup, then prepares the two original
// packet banks from their independently executed, invariant source template.
// The shared descriptor index must already exist when packet work is reached.
// No draw submission, event dispatch, callback ownership or root draw is
// invented. Each root is a complete contiguous0x19c0-byte image (queue-only
// requires0xfe8 bytes), validated before execution; lookup may use smaller
// related objects. Regions and all controls must be disjoint; successful stores and
// callback effects survive the first error. Same-state reentry is rejected.
Status run(State&,const World&,const Services&,const ntgui_packets::Index&,Word entry,Id object) noexcept;
}
