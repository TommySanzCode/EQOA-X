#pragma once
#include "../live_geometry_native/geometry.hpp"
namespace eqoa::ntgui_canonical_timers {
using Word=std::uint32_t;using Value=std::uint64_t;using Id=Word;
using Region=ntgui_live_geometry::Region;using World=ntgui_live_geometry::World;
enum class Status:Word {Ok,InvalidOwnership,UnknownEntry,UnmappedField,MissingService,ServiceFailure,Reentrant,DepthExceeded,BudgetExceeded,ReleasedReference};
struct State {Status status=Status::Ok;Word failed_at=0,depth=0,budget=0;bool callback_scope[8]{};};
struct Arguments {Value delay=0;Id widget=0;Value userdata=0;Id function=0,timer=0;};
struct Result {Id timer=0;};
struct Services {
 void*user=nullptr;
 // Pure lifetime observation from the actual allocator's ownership records.
 // It cannot mutate mapped bytes or reenter. Reading released storage is a
 // named native boundary, not fabricated readable PS2 memory.
 bool(*live)(void*,Id,bool&)=nullptr;
 // Complete original11b6f0/11b728 resource wrappers, including shared resource
 // accounting. A successful allocation must already be owned by that service.
 bool(*allocate)(void*,Word bytes,Id&)=nullptr;
 bool(*release)(void*,Id)=nullptr;
 bool(*allocation_error)(void*,Id message)=nullptr;
 // Actual expired function, after unlink/free. Only this service can call
 // run synchronously again, sharing native depth and operation budget.
 bool(*call)(void*,Id function,Value widget,Value userdata,Id payload)=nullptr;
 // Optional passive observation of a completed original global load. It cannot
 // change memory/control state, provide clock values, or call this owner.
 void(*observe_clock)(void*,Word raw)=nullptr;
};
// Original151b00/151b6c/151bd8 directly over the real queue+fbc/fc0, node
// bytes and global502efc. No duplicate list, clock or deferred writeback.
// Services may mutate mapped bytes; live loads and saved-next behavior follow
// original ordering. Regions/control descriptors remain fixed and disjoint.
// Original outputs are separate from native status; only registration publishes
// Result. Root class gates14ef48/14efd0 and actual resource/callback owners are
// separate requirements. First failure retains all completed source effects.
Status run(State&,const World&,const Services&,Word entry,Id queue,const Arguments&,Result&) noexcept;
}
