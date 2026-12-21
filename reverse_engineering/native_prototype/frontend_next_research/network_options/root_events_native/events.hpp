#pragma once
#include "../root_pointer_native/pointer.hpp"
namespace eqoa::ntgui_root_events {
namespace hierarchy=ntgui_hierarchy;
using Word=std::uint32_t;using Id=Word;using Record=hierarchy::Record;
enum class Status:Word {Ok,InvalidStorage,InvalidService,InvalidId,PointerFailure,HierarchyFailure,ServiceFailure,Reentrant,EventBudget};
struct State {Status status=Status::Ok;bool busy=false;Word popped=0;};
// IDs and storage remain fixed; callbacks may change the live field values.
struct Hooks {Id widget=0,enter=0,leave=0,timer=0;};
struct Storage {ntgui_pointer::State* pointer=nullptr;hierarchy::Storage* tree=nullptr;Hooks* hooks=nullptr;Word hook_count=0;State* state=nullptr;Word event_budget=0;};
struct Services {
 void* user=nullptr;
 bool (*advance_timers)(void*)=nullptr;
 bool (*cancel_timer)(void*,Id root,Id timer)=nullptr;
 bool (*invoke_list)(void*,Id head,Id widget,Id payload)=nullptr;
 bool (*dispatch_root)(void*,Id root,const Record&,hierarchy::Point,std::int64_t&)=nullptr;
 bool (*redraw)(void*,Id root)=nullptr;
};
// Actual14f668 order: pointer production, timers, one enabled check, live FIFO
// consumption. The borrowed slot is not copied: cancel can replace its target.
// Callback effects survive sticky failure. Synchronous pump reentry is rejected.
// All storage, IDs, service pointers and budget remain owned/fixed throughout;
// callbacks may alter widget values, hooks and valid queue content/indices.
// hierarchy State.clock is the single live source clock, including any update
// performed by an explicit timer service after pointer production.
Status pump(Storage&,const Services&) noexcept;
// Bounded bridge to frozen150d78. Event fields are sampled once; callers must
// keep this dequeued record unchanged throughout the nested hierarchy call.
hierarchy::Status dispatch_hierarchy(hierarchy::Storage&,const hierarchy::Services&,
 Id root,const Record&,hierarchy::Point,std::int64_t&) noexcept;
}
