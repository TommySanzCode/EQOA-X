#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_callbacks {
using Word=std::uint32_t;using Id=Word;
// IDs map owned source addresses, strictly increasing in the borrowed array.
// Zero is a null list, never a node ID.
// The eight words preserve all32 original bytes, including unused fields.
struct Node {Id id=0;Word words[8]{};};
struct Frame {Id current=0;};
enum class Status:Word {Ok,InvalidStorage,InvalidId,InvalidService,ServiceFailure,DepthExceeded,BudgetExceeded,AliasedOutput};
struct State {Status status=Status::Ok;Word depth=0,remaining=0;};
struct Storage {Node* nodes=nullptr;Word count=0;Frame* frames=nullptr;Word capacity=0;State* state=nullptr;};
struct Services {
 void* user=nullptr;
 // Allocation returns a fresh owned32-byte node ID (or zero on ordinary
 // allocation failure). Its initial unused bytes belong to the allocator.
 bool (*allocate)(void*,Word bytes,Id&)=nullptr;
 bool (*release)(void*,Id)=nullptr;
 bool (*call)(void*,Id function,Id widget,std::uint64_t user_data,Id payload)=nullptr;
};
// Caller configures a finite remaining-operation budget at an outer boundary.
// Nested invocations and registrations use the same borrowed depth/budget.
// Services may modify live node contents and register nested callbacks. Node
// IDs/array, frame storage, descriptor and State fields remain exclusively
// owned by this implementation until the complete outer call returns.
// A first native error is sticky; prior source side effects are retained.
Status prepend(Storage&,const Services&,Id head,Id function,std::uint64_t user_data,Id& output) noexcept;
Status invoke(Storage&,const Services&,Id head,Id widget,Id payload=0) noexcept;
// Original recursive destruction frees the tail first. Borrowed frames retain
// pending ancestor IDs while real release services execute; no native heap.
Status destroy(Storage&,const Services&,Id head) noexcept;
// Original1514a4 and1514d0 operate on head arrays. Zero-length permits null.
Status clear(Storage&,Id* heads,Word count) noexcept;
Status dispose(Storage&,const Services&,Id* heads,Word count) noexcept;
}
