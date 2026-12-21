#pragma once
#include <cstdint>

namespace eqoa_frontend { namespace original_timer {
// Recovered SUPPORT 0x804700/0x804780/0x8047c0/0x8047f8.
// This is an event-domain implementation, not an elapsed-millisecond clock.
struct State {
    std::uint64_t system_time=0;
    std::uint32_t timer_mode=0;
    std::int32_t handler_id=0;
    std::uint32_t ready=0;
};
enum class Operation { DisableIntc, WriteMode, WriteTarget, AddHandler,
    EnableIntc, RemoveHandler, Sync, EnableInterrupts };
struct Port {
    // Required explicit service. AddHandler returns the real handler ID/result.
    // Other returns are ignored by the original functions.
    std::int32_t (*operation)(Operation,std::uint32_t,std::uint32_t,std::int32_t,void*)=nullptr;
    void* context=nullptr;
};
inline bool initialize(State& s,const Port& p) {
    if(!p.operation)return false;
    s.system_time=0; // delay slot before DisableIntc
    p.operation(Operation::DisableIntc,9,0,0,p.context);
    s.timer_mode=0x5c1;
    p.operation(Operation::WriteMode,s.timer_mode,0,0,p.context);
    p.operation(Operation::WriteTarget,0x493e,0,0,p.context);
    s.handler_id=p.operation(Operation::AddHandler,9,0x8047c0,-1,p.context);
    p.operation(Operation::EnableIntc,9,0,0,p.context);
    // The source does not inspect AddIntcHandler's result.
    s.ready=1;
    return true;
}
inline bool close(State& s,const Port& p) {
    if(!p.operation)return false;
    s.ready=0;
    p.operation(Operation::DisableIntc,9,0,0,p.context);
    p.operation(Operation::RemoveHandler,9,static_cast<std::uint32_t>(s.handler_id),0,p.context);
    p.operation(Operation::EnableIntc,9,0,0,p.context);
    return true;
}
inline bool delivered_interrupt(State& s,const Port& p) {
    if(!p.operation)return false;
    s.system_time+=std::uint64_t(2); // daddiu wraps, including bit63/bit64 crossings
    p.operation(Operation::WriteMode,s.timer_mode,0,0,p.context);
    p.operation(Operation::Sync,0,0,0,p.context);
    p.operation(Operation::EnableInterrupts,0,0,0,p.context);
    return true; // original handler returns integer zero; bool reports service availability
}
inline std::uint64_t get_time(const State& s){return s.system_time;}
constexpr std::uint32_t counter_ticks_per_second=147456000u/16u;
constexpr std::uint32_t compare_ticks=18750u;
// Nominal rate only: 2 * floor(counter_ticks/18750), given zero phase and every
// interrupt delivered. No native clock adapter is installed by this header.
inline std::uint64_t ideal_time_from_counter_ticks(std::uint64_t ticks) {
    return (ticks/compare_ticks)*std::uint64_t(2);
}
}}
