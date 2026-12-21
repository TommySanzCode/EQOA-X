#pragma once
#include "copy_prohibition_contract.hpp"
#include <cstdint>

namespace eqoa_frontend { namespace startup_title {
// SETUP title startup only. The existing active-Play completion branch remains
// with its runtime owner; do not dispatch those completions through this API.
enum class Boundary { None, MissingChildRemoval, MissingMemoryWindow,
    MissingStatus, UnsupportedStatus, MissingFocus, MissingVolumeApplication };
struct CopyReport {
    copy_prohibition::NativeProtection native=copy_prohibition::NativeProtection::Unsupported;
    std::int32_t original_return=0;
    bool original_return_available=false;
    bool external_copy_enforced=false;
};
struct Status { std::int64_t result=-1;bool supported=false; };
struct State {
    std::uint32_t counter=0,ready=0;
    std::uintptr_t pending_child=0;
    Boundary boundary=Boundary::None;
    CopyReport copy{};
};
struct Services {
    void (*remove_child)(std::uintptr_t,void*)=nullptr;
    void (*open_memory)(int initial_node,int center_x,int center_y,void*)=nullptr;
    Status (*storage_status)(void*)=nullptr; // actual VIMemCardStatus(NULL) analogue
    CopyReport (*copy_prohibit)(void*)=nullptr; // absence is reported, never faked
    void (*apply_volume_class)(unsigned,void*)=nullptr; // class0 then class1
    void (*focus_title)(void*)=nullptr;
    void* context=nullptr;
};
inline bool stop(State& s,Boundary b){s.boundary=b;return false;}
inline void child_close_message(State& s,std::uintptr_t child){s.pending_child=child;}
inline bool startup_complete_message(State& s,const Services& c,int result){
    (void)result; // startup branch ignores completion value (active-Play does not)
    if(s.boundary!=Boundary::None)return false;
    if(!c.focus_title)return stop(s,Boundary::MissingFocus);
    c.focus_title(c.context);
    ++s.counter; // original addiu wrap in 32-bit field; no readiness change here
    return true;
}
inline bool frame(State& s,const Services& c){
    if(s.boundary!=Boundary::None)return false;
    if(s.pending_child){
        if(!c.remove_child)return stop(s,Boundary::MissingChildRemoval);
        c.remove_child(s.pending_child,c.context);s.pending_child=0;
    }
    const auto signed_counter=s.counter<0x80000000u?std::int64_t(s.counter):std::int64_t(s.counter)-0x100000000LL;
    if(signed_counter<30){s.ready=0;++s.counter;}
    if(s.counter==30){
        s.counter=31;
        if(!c.open_memory)return stop(s,Boundary::MissingMemoryWindow);
        c.open_memory(30,320,236,c.context);
    }
    if(s.counter==32){
        s.counter=33;
        if(!c.storage_status)return stop(s,Boundary::MissingStatus);
        const auto status=c.storage_status(c.context);
        if(!status.supported)return stop(s,Boundary::UnsupportedStatus);
        if(status.result!=0){s.counter=30;return true;}
        s.ready=1;++s.counter;
        s.copy=c.copy_prohibit?c.copy_prohibit(c.context):CopyReport{};
        // Source never checks CopyProhibit's return. An unimplemented native
        // capability is visible in the report and does not invent a menu error.
        if(!c.apply_volume_class)return stop(s,Boundary::MissingVolumeApplication);
        c.apply_volume_class(0,c.context);c.apply_volume_class(1,c.context);
    }
    return true;
}
}}
