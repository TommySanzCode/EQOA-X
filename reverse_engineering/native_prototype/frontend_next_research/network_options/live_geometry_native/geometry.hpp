#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_live_geometry {
using Word=std::uint32_t; using Id=Word;
struct Region { Id address=0; std::uint8_t* data=nullptr; std::size_t bytes=0; };
struct World { const Region* regions=nullptr; std::size_t count=0; };
enum class Status:Word { Ok,InvalidOwnership,UnknownEntry,UnmappedField,InvalidQueue,TraversalLimit,MissingService,ServiceFailure,Reentrant,MissingMethod };
struct State { Status status=Status::Ok; bool busy=false; };
struct Services {
 void* user=nullptr;
 // Optional original parent +d0/+d4 methods. A nonzero live method requires
 // this synchronous service. It may change region bytes, including parent,
 // class and cached-root fields. It cannot change region/control descriptors.
 bool (*parent_notify)(void*,Id method,Id parent,Id child)=nullptr;
 // Actual150cbc list insertion, supplied by the retained Children owner.
 // The bool return says execution completed; source insertion result is
 // separate and is intentionally ignored by original150bf0.
 bool (*list_insert)(void*,Id parent,Id child,Word& source_result)=nullptr;
 // Other inherited virtual services: arguments exclude the object. The
 // array is borrowed only for this call and contains exactly count words.
 bool (*invoke)(void*,Id method,Id object,const Word* arguments,std::size_t count)=nullptr;
};
struct Result { Word value=0; };
// Original entry IDs:14e194 position,14e218 size,14e390 bias,14cfe4 root,
// 152360 refresh,1516ac redraw,151ee8 enqueue,14b164 class membership,
// 14d18c/14d1b8 optional parent notifications,14ebb0/14ebbc dirty.
// Also150bf0 Composite attach,150c98 detach,150ae4/150ad0 child propagation,
// 14d208/14d160 optional dc/e0 notifications,14d734/14d73c Core no-ops.
// Attachment executes actual coordination plus root enqueue; list ownership,
// inherited context/draw methods remain explicit executed service boundaries.
// a,b are signed32 input bit patterns. Undefined original return registers are
// not exposed: only root, enqueue and class membership publish a source value.
// Regions are disjoint positive virtual-address images (at most128), max1MiB
// each. Globals502ee8(root class),502ed4(refresh class),502efc(clock) are read
// live from mapped regions. Root refresh owns the real queue at root+9d0.
// State/World/descriptors/Services/Result and region backing storage must be
// disjoint. Invalid ownership changes nothing. Once owned, first errors stick;
// already completed source stores survive service or field failure. Same-state
// reentry latches Reentrant. Acyclic traversal is bounded to64 nodes/classes.
Status run(State&,const World&,const Services&,Word entry,Id object,Word a,Word b,Result&) noexcept;
}
