#pragma once
#include "../live_geometry_native/geometry.hpp"
namespace eqoa::ntgui_scene_events {
using Word=std::uint32_t;using Value=std::uint64_t;using Id=Word;
using Region=ntgui_live_geometry::Region;using World=ntgui_live_geometry::World;
enum class CallbackStatus:Word {Ok,InvalidOwnership,UnmappedField,MissingService,ServiceFailure,ReleasedReference,Reentrant,DepthExceeded,BudgetExceeded};
struct CallbackState {CallbackStatus status=CallbackStatus::Ok;Word failed_at=0,depth=0,budget=0;bool callback_scope[16]{};};
struct CallbackServices {
 void*user=nullptr;
 // Pure real allocation/lifetime lookup; never changes bytes or reenters.
 bool(*live)(void*,Id,bool&)=nullptr;
 // Actual registered function; may mutate canonical nodes or invoke nested
 // lists. Widget/payload and userdata preserve all64 original register bits.
 bool(*call)(void*,Id function,Value widget,Value userdata,Value payload)=nullptr;
};
// Original151524 over actual retained callback allocation bytes. This owner
// reads current->next after the actual function returns. It supplies no action,
// registration, deletion or successful unknown callback. Payload ownership is
// the caller's; no uninitialized PS2 stack bytes are synthesized here.
CallbackStatus invoke(CallbackState&,const World&,const CallbackServices&,Id head,Value widget,Value payload) noexcept;
}
