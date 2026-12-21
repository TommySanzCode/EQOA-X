#ifndef EQOA_REU_FIXED_TIMING_PLAN_HPP
#define EQOA_REU_FIXED_TIMING_PLAN_HPP
// Authored event planner only. Events never invoke physics, scene, effects or state copies.
#include <cstdint>
#include <cstddef>
#include <limits>

namespace eqoa_camera_dynamics {
enum class EventKind {Effects,ClockSkip,ClockAdvance,Physics,Move,Commit,ClearForces,SetCamera};
inline const char* event_name(EventKind kind){
    switch(kind){case EventKind::Effects:return "effects";case EventKind::ClockSkip:return "clock_skip";
        case EventKind::ClockAdvance:return "clock_advance";case EventKind::Physics:return "physics";
        case EventKind::Move:return "move";case EventKind::Commit:return "commit";
        case EventKind::ClearForces:return "clear_forces";default:return "set_camera";}
}
struct ScheduleInput {std::int64_t scene,current,committed;std::int32_t step,gap;};
struct Event {EventKind kind;std::int64_t consume_ms=0,time=0;float dt=0.0f;};
// Diagnostic storage bound, not original game behavior. The exact same
// authored event planner runs below, with at most64 events per outer call.
struct FixedEvents {
    Event data[64]{};unsigned used=0;bool overflow=false;
    void reserve(std::size_t){}
    void push_back(Event e){if(used<64)data[used++]=e;else overflow=true;}
    void clear(){used=0;}
    const Event* begin()const{return data;}const Event* end()const{return data+used;}
};
struct ScheduleResult {
    bool valid=false,has_elapsed=false;const char* error=nullptr;
    std::int64_t elapsed=0,current=0,committed=0,simulated_ms=0,skipped_ms=0;
    unsigned physics_steps=0,commits=0;FixedEvents events;
};
inline bool checked_subtract(std::int64_t a,std::int64_t b,std::int64_t& output){
    if((b>0&&a<std::numeric_limits<std::int64_t>::min()+b)||(b<0&&a>std::numeric_limits<std::int64_t>::max()+b))return false;
    output=a-b;return true;
}
inline bool checked_add_positive(std::int64_t a,std::int64_t b,std::int64_t& output){
    if(b<0||a>std::numeric_limits<std::int64_t>::max()-b)return false;
    output=a+b;return true;
}
inline ScheduleResult plan_timing(const ScheduleInput& input){
    ScheduleResult result;result.current=input.current;result.committed=input.committed;
    if(input.step<=0||input.gap<=0){result.error="invalid_timing_limits";return result;}
    if(!checked_subtract(input.scene,input.committed,result.elapsed)){result.error="elapsed_overflow";return result;}
    result.has_elapsed=true;const auto retained=result.elapsed>0?(result.elapsed<input.gap?result.elapsed:input.gap):0;
    const std::int64_t count=(retained+input.step-1)/input.step;
    const std::int64_t events_needed=result.elapsed==0?5:3+count*4+(result.elapsed>input.gap?2:0);
    if(events_needed>64){result.error="event_limit";return result;}
    result.events.reserve(static_cast<std::size_t>(events_needed));
    result.events.push_back({EventKind::Effects,0,0,static_cast<float>(result.elapsed)*0.001f});
    if(result.elapsed==0){
        result.events.push_back({EventKind::Move});
        result.committed=result.current;++result.commits;
        result.events.push_back({EventKind::Commit,0,result.committed});
    } else if(result.elapsed>0){
        auto remaining=result.elapsed;
        while(remaining>0){
            const bool skip=remaining>input.gap;
            const std::int64_t consume=skip?remaining-input.gap:(remaining<input.step?remaining:input.step);
            if(!checked_add_positive(result.committed,consume,result.current)){
                result.error="timestamp_overflow";result.events.clear();return result;
            }
            result.events.push_back({skip?EventKind::ClockSkip:EventKind::ClockAdvance,consume,result.current});
            if(skip)result.skipped_ms+=consume;
            else {
                result.simulated_ms+=consume;++result.physics_steps;
                result.events.push_back({EventKind::Physics,0,0,static_cast<float>(static_cast<std::int32_t>(consume))*0.001f});
                result.events.push_back({EventKind::Move});
            }
            remaining-=consume;result.committed=result.current;++result.commits;
            result.events.push_back({EventKind::Commit,0,result.committed});
        }
    }
    result.events.push_back({EventKind::ClearForces});result.events.push_back({EventKind::SetCamera});
    if(result.events.overflow){result.error="fixed_event_storage_overflow";result.events.clear();return result;}
    result.valid=true;return result;
}
} // namespace eqoa_camera_dynamics
#endif
