#pragma once
#include <cstdint>
namespace eqoa::ntgui_common_controls {
using Word=std::uint32_t;using Value=std::uint64_t;
enum class Status:Word {Ok,InvalidInput,ServiceFailure,Reentrant};
struct State {Status status=Status::Ok;Word failed_entry=0,completed_calls=0;bool busy=false;};
struct Services {
 void* user=nullptr;
 // Real14c93c transaction, one property11 with the complete64-bit value.
 bool(*properties)(void*,Word target,Value enabled)=nullptr;
 // Real14d070 wrapper dispatches the live class+100 method. No return observed.
 bool(*opacity)(void*,Word target,Value opacity)=nullptr;
};
// Borrowed live globals1b8cf0/cf4/cf8/cfc in original order: button/bitmap pairs.
// Services may change these globals. Reads retain their original call order.
// This component never constructs or fabricates the corresponding objects.
// Native errors latch the first failure; successful prefixes are not replayed.
Status set(State&,const Services&,Word(&live_globals)[4],Word target,Value enabled,Value opacity) noexcept;
Status hide(State&,const Services&,Word(&live_globals)[4]) noexcept;
}
