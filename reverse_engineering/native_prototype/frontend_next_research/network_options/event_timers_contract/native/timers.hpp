#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_timers {
using Word=std::uint32_t;using Id=Word;
enum class Status:Word {Ok,InvalidStorage,InvalidId,InvalidService,ServiceFailure,AliasedOutput,Reentrant,DepthExceeded,BudgetExceeded,ReleasedReference};
// IDs map stable owned32-byte source slots, in increasing nonzero order.
// The service owns the real allocation. Live means the slot has been admitted
// and its allocation has not successfully been released by this component.
struct Node {Id id=0;Word words[8]{};bool live=false;};
struct Frame {bool callback_scope=false;};
struct State {Id head=0;std::uint64_t previous=0;Status status=Status::Ok;Word depth=0,budget=0;};
struct Storage {Node* nodes=nullptr;Word count=0;Frame* frames=nullptr;Word capacity=0;State* state=nullptr;};
struct Services {
 void* user=nullptr;
 // Exact original global signed32 clock load; no conversion/cadence assumed.
 bool (*clock)(void*,Word&)=nullptr;
 // Actual11b6f0/11b728 ownership boundaries (shared allocation accounting is
 // the resource service's responsibility). Zero is ordinary allocation failure.
 bool (*allocate)(void*,Word bytes,Id&)=nullptr;
 bool (*release)(void*,Id)=nullptr;
 bool (*allocation_error)(void*,Id original_message)=nullptr;
 bool (*call)(void*,Id function,std::uint64_t widget,std::uint64_t user_data,Id payload)=nullptr;
};
// Borrowed descriptor/nodes/frames/state/services must be disjoint. Callbacks
// can modify live node words and call these operations synchronously from call;
// allocate/release/clock/error services must not reenter. IDs, live flags and
// control fields remain exclusive to this module. All native errors are sticky.
// Caller supplies finite shared budget and depth storage at outer boundary.
Status schedule(Storage&,const Services&,std::uint64_t delay,Id widget,std::uint64_t userdata,Id function,Id& output) noexcept;
Status cancel(Storage&,const Services&,Id timer) noexcept;
Status advance(Storage&,const Services&) noexcept;
}
