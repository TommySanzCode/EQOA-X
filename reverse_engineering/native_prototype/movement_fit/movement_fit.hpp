#ifndef EQOA_MOVEMENT_FIT_HPP
#define EQOA_MOVEMENT_FIT_HPP
// Reconstructed CalcFit/CalcFloor and the post-fit portion of Move.
// Synthetic SUPPORT addresses and the exact instruction oracle are recorded in
// SOURCE_EVIDENCE.json. This is new portable code, not recovered original C++.
#include "../collision_skitter/collision_skitter.hpp"
#include <cstdint>

namespace eqoa_movement_fit {
using Vec3=eqoa_collision_skitter::Vec3;
using Ray=eqoa_collision_skitter::Ray;
struct Sphere { Ray ray{}; float radius=0, inverse_radius=0; };
struct Filter {
    std::int32_t excluded=-1,actor=-1,sprite=-1,attachment=-1;
};
struct State { std::uint32_t flags; Vec3 floor_normal; };
struct Parameters { float span,radius; std::int32_t excluded_actor; };
// A provider boundary failure is NOT an original Init failure or scene miss.
struct Call { bool supported; std::int32_t result; };
enum class Completion : std::uint32_t { Complete=0, OriginalInitFailure=1, UnsupportedProvider=2 };
struct Event {
    Sphere before{},after{}; Filter filter_before{},filter_after{};
    std::int32_t query_return=0; std::uint32_t flags_before=0;
};
struct Result {
    Completion completion=Completion::Complete;
    std::int32_t original_return=0;
    Vec3 floor{},ceiling{};
    Filter filter{};
    std::uint32_t init_count=0,query_count=0;
    Event events[2]{};
};
inline bool floor_filter_excludes(std::int32_t actor_sprite_type) {
    // 0x8a3f00 invokes the type service, then compares with numeric type 5.
    // It does not invoke the base excluded-actor predicate.
    return actor_sprite_type==5;
}
inline Vec3 hit_point(const Ray& q) {
    return {q.delta.x*q.hit_time+q.start.x,
            q.delta.y*q.hit_time+q.start.y,
            q.delta.z*q.hit_time+q.start.z};
}
// Direct sphere Init semantics for the finite arithmetic provider. There is no
// original radius sign/coordinate bound check here. A bounded scene adapter must
// report its limitations separately through Call.supported.
inline Call initialize(Sphere& q,Vec3 start,Vec3 end,float radius) {
    q.ray={}; q.ray.start=start; q.ray.end=end;
    q.ray.delta={end.x-start.x,end.y-start.y,end.z-start.z};
    q.ray.current_direction=q.ray.delta;
    const Vec3 d=q.ray.delta;
    q.ray.length=std::sqrt((d.x*d.x+d.y*d.y)+d.z*d.z);
    if(q.ray.length!=0.0f) {
        q.ray.inverse_length=1.0f/q.ray.length;
        q.ray.current_direction={d.x*q.ray.inverse_length,d.y*q.ray.inverse_length,d.z*q.ray.inverse_length};
    }
    q.radius=radius;q.inverse_radius=radius==0.0f?0.0f:1.0f/radius;
    q.ray.reference_direction=q.ray.current_direction;
    q.ray.hit_time=1.0f;q.ray.tag=-1;
    return {true,0};
}
// Provider::init(Sphere&,start,end,radius) and ::query(Sphere&,Filter&)
// return explicit supported/result pairs. Filter is initialized ONCE and reused
// for the upper query; the original scene may retain a previous actor result.
// Separate value inputs make caller/output aliasing outside this interface.
template<class Provider>
Result calculate(State& state,const Parameters& p,std::int32_t supplied,
                 Vec3 candidate,Provider& provider,bool floor_only=false,
                 Vec3 initial_floor={},Vec3 initial_ceiling={}) {
    Result r{};r.floor=initial_floor;r.ceiling=initial_ceiling;
    r.filter={p.excluded_actor,-1,-1,-1};
    state.flags&=~std::uint32_t(0x400);
    r.floor=candidate;r.floor.y=candidate.y-p.span;
    Sphere sphere{};
    auto init=[&](Vec3 end) {
        ++r.init_count;const Call c=provider.init(sphere,candidate,end,p.radius);
        if(!c.supported){r.completion=Completion::UnsupportedProvider;return false;}
        if(c.result<0){r.completion=Completion::OriginalInitFailure;r.original_return=-1;return false;}
        return true;
    };
    auto query=[&]() {
        Event& e=r.events[r.query_count++];e.before=sphere;
        e.filter_before=r.filter;e.flags_before=state.flags;
        const Call c=provider.query(sphere,r.filter);
        e.after=sphere;e.filter_after=r.filter;e.query_return=c.result;
        if(!c.supported)r.completion=Completion::UnsupportedProvider;
        return c;
    };
    if(!init(r.floor))return r;
    const Call lower=query();if(!lower.supported)return r;
    if(lower.result!=0) {
        r.floor=hit_point(sphere.ray);state.floor_normal=sphere.ray.normal;
        if(r.filter.actor==-1)state.flags|=0x400;
    } else {
        r.floor=sphere.ray.end;state.floor_normal={0.0f,0.0f,0.0f};
    }
    if(floor_only)return r;
    r.ceiling=candidate;
    // 0x8a38d0/0x8a3968 ADD.S doubles span BEFORE adding floor Y.
    // The old decompiler text incorrectly suggested two sequential floor adds.
    const float twice_span=p.span+p.span;
    r.ceiling.y=r.floor.y+twice_span;
    if(supplied!=0)return r;
    if(!init(r.ceiling))return r;
    const Call upper=query();if(!upper.supported)return r;
    r.ceiling=upper.result!=0?hit_point(sphere.ray):sphere.ray.end;
    return r;
}
struct ResponseState {
    std::uint32_t flags,committed_flags;
    Vec3 floor_normal,raised_position;
    float floor_height,committed_floor_height,velocity_y,vertical_offset;
};
struct ResponseParameters {float fit_span,center_height,step_threshold,max_drop;};
// Exact finite branch/order seam 0x8a2f1c..0x8a30bc, AFTER successful CalcFit,
// including the delay-slot Z store before GetEnvFlags executes. Raised position
// is still sphere-center space.
inline void respond(ResponseState& s,const ResponseParameters& p,
                    Vec3 previous_raised,Vec3 floor,Vec3 ceiling) {
    if(ceiling.y-floor.y<p.fit_span) {
        s.raised_position=previous_raised;return;
    }
    const float gap=s.raised_position.y-floor.y;
    if((s.flags&0x18fc)==0) {
        const bool rising=gap<p.center_height;
        if(!rising && !(s.floor_height-floor.y<p.max_drop)) {
            s.flags&=~std::uint32_t(1);return;
        }
        s.raised_position.y=floor.y+p.center_height;
        s.floor_height=floor.y;s.flags|=1;s.velocity_y=0.0f;
        if(s.committed_flags&1) {
            const float delta=floor.y-s.committed_floor_height;
            const bool step=rising?p.step_threshold<delta:delta< -p.step_threshold;
            if(step&&0.9f<s.floor_normal.y)s.vertical_offset=s.vertical_offset-delta;
        }
    } else if(gap<p.center_height) {
        s.raised_position.y=floor.y+p.center_height;
        s.floor_height=floor.y;s.velocity_y=0.0f;s.flags|=1;
    } else s.flags&=~std::uint32_t(1);
}
} // namespace eqoa_movement_fit
#endif
