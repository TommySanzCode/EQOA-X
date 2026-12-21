#pragma once
#include "../animation_native/animation.hpp"
namespace eqoa::ntgui_initial_transition {
using U=std::uint32_t;using I=std::int32_t;
struct Ids { U screen=0,sidebar=0,labels[4]{},rows[4]{},footer[2]{}; };
struct State { U task=0,allow=0,busy=0,selected=0,deferred=0; };
struct Services {
    bool (*reset_controls)(void*)=nullptr;
    bool (*shared_fade)(void*,U,U)=nullptr;
    bool (*opacity)(void*,U,I)=nullptr;
    bool (*show)(void*,U)=nullptr;
    bool (*config)(void*,U,I&)=nullptr;
    bool (*audio)(void*,I,I,I,I)=nullptr;
    // Explicit task construction/registration boundary; callback ID is opaque.
    bool (*task)(void*,U,U&)=nullptr;
    bool (*device)(void*,I&)=nullptr;
    bool (*erase_setting)(void*,U)=nullptr;
    bool (*footer)(void*,U)=nullptr;
    bool (*selection)(void*,U&)=nullptr;
};
enum class Status:U { Ok,Unbound,InvalidBinding,AlreadyBound,AlreadyStarted,UnsupportedPool,AnimationFailure,ServiceFailure,InvalidCallback,InvalidSelection,NotStarted,ReentrantTick };
// Initial state0 transition5 only. Caller preserves original surrounding frame
// order and supplies live widget/IO services; no service success is invented.
class Transition {
public:
    Transition()=default;
    Transition(const Transition&)=delete;Transition& operator=(const Transition&)=delete;
    Status bind(ntgui_animation::Pool&,Ids,Services,void*,U flags) noexcept;
    Status begin() noexcept;
    // Use this gate, not a direct Pool tick, so any prior coordinator failure
    // leaves already queued records and their geometry unchanged.
    Status tick() noexcept;
    // Forward only the original IDs owned by this coordinator from Pool callback.
    bool callback(U id,U target,ntgui_animation::Record&) noexcept;
    Status status() const noexcept {return status_;}
    // Deferred is a queued ID only. The original later cursor-routing phase
    // applies it after input unblocks; this component never moves focus itself.
    const State& state() const noexcept {return state_;}
private:
    ntgui_animation::Pool* pool_=nullptr;Ids ids_{};Services services_{};void* user_=nullptr;
    U flags_=0;State state_{};Status status_=Status::Unbound;bool started_=false,updating_=false,dispatching_=false;
    bool fail(Status) noexcept;
    bool accept(bool) noexcept;
    bool emit(const ntgui_animation::Record&) noexcept;
    __attribute__((noinline)) bool rectangle(U,U,I,I,I,I,I,I) noexcept;
    bool row(U) noexcept;
    bool complete_fade() noexcept;
    bool dispatch(U,U,ntgui_animation::Record&) noexcept;
};
}
