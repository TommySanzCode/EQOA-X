#pragma once
#include <cstddef>
#include <cstdint>
namespace eqoa::ntgui_links {
using Word=std::uint32_t;using Id=Word;
// Stable source-address IDs. All eight original words, including unused bytes,
// survive insertion, removal and movement. Sentinels are borrowed, never freed.
struct Node {Id id=0;Word words[8]{};bool live=false,sentinel=false;};
struct Parent {Id id=0,sentinel=0,selected=0;};
enum class Status:Word {Ok,InvalidStorage,InvalidId,InvalidService,ServiceFailure,Reentrant,BudgetExceeded,AliasedOutput,InvalidList,ResourceConflict};
struct State {Status status=Status::Ok;bool busy=false;Word remaining=0;};
struct Storage {Node* nodes=nullptr;Word count=0;Parent* parents=nullptr;Word parent_count=0;State* state=nullptr;};
struct Services {
 void* user=nullptr;
 // Return zero for ordinary allocation exhaustion. A nonzero result must be a
 // free non-sentinel node in Storage; initialize only its eight allocator bytes.
 bool (*allocate)(void*,Word bytes,Id&)=nullptr;
 bool (*release)(void*,Id)=nullptr;
};
// The owner alone mutates descriptors, IDs, liveness, links, Parent and State.
// Resource services may inspect them, but may not reenter this owner. Failure
// is sticky and preserves completed source effects; no fabricated rollback.
Status initialize(Storage&,Id sentinel) noexcept; //152678: count is NOT cleared.
Status insert_before(Storage&,const Services&,Id widget,Id before,Id& result) noexcept; //15268c
Status erase_node(Storage&,const Services&,Id node) noexcept; //1526f0
Status move_before(Storage&,Id before,Id node) noexcept; //152720
Status add_child(Storage&,const Services&,Id parent,Id widget,Word& inserted) noexcept; //150cbc
Status remove_child(Storage&,const Services&,Id parent,Id widget) noexcept; //150d08
Status tail_child(Storage&,Id parent,Id widget) noexcept; //14fa50
// Generic14c3b8 remains the frozen factory owner's responsibility. Its actual
//150bf0 attachment also propagates geometry/opacity and invalidates the root;
// this component supplies its exact list suboperation, not those other services.
}
