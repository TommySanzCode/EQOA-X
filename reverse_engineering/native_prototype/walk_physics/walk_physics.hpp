#ifndef EQOA_WALK_PHYSICS_HPP
#define EQOA_WALK_PHYSICS_HPP

#include <cmath>
#include <cstdint>
#include <limits>

// Authored finite reconstruction of SUPPORT VIWalkControl::UpdatePhysics,
// analysis address 0x008a2498. This is one step, before AutoPitch and Move.
// Compile with fast math disabled and floating-point contraction disabled.
namespace eqoa_walk_physics {
static_assert(sizeof(float)==4 && std::numeric_limits<float>::is_iec559,
              "binary32 float required");
struct Vec3 { float x,y,z; };
struct State {
    std::uint32_t flags;
    Vec3 position,angles,linear_velocity,angular_velocity,linear_force,angular_force;
    float vertical,target_heading;
};
struct Committed { std::uint32_t flags; float pitch,vertical; };
struct Parameters {
    float smoothing_limit,pitch_minimum,pitch_maximum;
    float grounded_damping,airborne_damping,environment_damping,angular_damping;
};
struct Input {
    State current;
    Committed committed;
    Parameters parameters;
    Vec3 gravity,wgravity;
    std::int32_t gravity_enabled;
    float dt;
};
struct Diagnostics {
    const char *smoothing_branch,*damping_source,*gravity_source;
    float linear_damping_base,linear_damping_factor,angular_damping_factor;
    Vec3 effective_force,preconstraint_angles;
    float comparison_target;
    const char *heading_branch,*pitch_branch;
};
struct Result { bool valid; const char* error; State state; Diagnostics diagnostics; };
static_assert(sizeof(State)==84 && sizeof(Input)==156,"unexpected diagnostic record layout");

inline bool bounded(float v) { return std::isfinite(v) && std::fabs(v)<=1000000.0f; }
inline bool bounded(Vec3 v) { return bounded(v.x)&&bounded(v.y)&&bounded(v.z); }
inline bool finite(Vec3 v) { return std::isfinite(v.x)&&std::isfinite(v.y)&&std::isfinite(v.z); }
inline bool finite(const State& s) {
    return finite(s.position)&&finite(s.angles)&&finite(s.linear_velocity)&&finite(s.angular_velocity)
        &&finite(s.linear_force)&&finite(s.angular_force)&&std::isfinite(s.vertical)&&std::isfinite(s.target_heading);
}
inline bool valid_input(const Input& in) {
    const State& s=in.current; const Parameters& p=in.parameters;
    return bounded(s.position)&&bounded(s.angles)&&bounded(s.linear_velocity)&&bounded(s.angular_velocity)
        &&bounded(s.linear_force)&&bounded(s.angular_force)&&bounded(s.vertical)&&bounded(s.target_heading)
        &&bounded(in.committed.pitch)&&bounded(in.committed.vertical)&&bounded(in.gravity)&&bounded(in.wgravity)
        &&bounded(p.smoothing_limit)&&p.smoothing_limit>=0.0f
        &&bounded(p.pitch_minimum)&&bounded(p.pitch_maximum)&&p.pitch_minimum<=p.pitch_maximum
        &&bounded(p.grounded_damping)&&p.grounded_damping>0.0f&&p.grounded_damping<=1.0f
        &&bounded(p.airborne_damping)&&p.airborne_damping>0.0f&&p.airborne_damping<=1.0f
        &&bounded(p.environment_damping)&&p.environment_damping>0.0f&&p.environment_damping<=1.0f
        &&bounded(p.angular_damping)&&p.angular_damping>0.0f&&p.angular_damping<=1.0f
        &&bounded(in.dt)&&in.dt>=0.0f&&in.dt<=1.0f;
}
inline void integrate(float& position,float& velocity,float force,float dt,float a,float b,float k) {
    // Original grouping: a=(dt*dt)*k and b=dt*k are precomputed separately.
    position=(position+force*a)+velocity*b;
    velocity=(velocity+force*dt)*k;
}
inline Result update_physics(const Input& in) {
    Result r{};
    if(!valid_input(in)) { r.error="invalid_physics_input"; return r; }
    r.state=in.current;
    State& s=r.state; Diagnostics& d=r.diagnostics; const Parameters& p=in.parameters;
    s.vertical=in.committed.vertical;
    d.smoothing_branch="zero_unchanged";
    if(s.vertical>0.0f) {
        const float v=s.vertical-in.dt*6.0f;
        if(v<0.0f) { s.vertical=0.0f; d.smoothing_branch="positive_zero"; }
        else if(p.smoothing_limit<v) { s.vertical=p.smoothing_limit; d.smoothing_branch="positive_limit"; }
        else { s.vertical=v; d.smoothing_branch="positive_step"; }
    } else if(s.vertical<0.0f) {
        const float v=s.vertical+in.dt*6.0f;
        const float lower=-p.smoothing_limit;
        const float limited=lower<=v?v:lower;
        if(limited>0.0f) { s.vertical=0.0f; d.smoothing_branch="negative_zero"; }
        else { s.vertical=limited; d.smoothing_branch=lower<=v?"negative_step":"negative_limit"; }
    }
    if(s.flags&0x18fcu) { d.linear_damping_base=p.environment_damping; d.damping_source="environment"; }
    else if(s.flags&1u) { d.linear_damping_base=p.grounded_damping; d.damping_source="grounded"; }
    else { d.linear_damping_base=p.airborne_damping; d.damping_source="airborne"; }
    d.linear_damping_factor=std::pow(d.linear_damping_base,in.dt);
    d.effective_force=s.linear_force;
    d.gravity_source="disabled";
    if(in.gravity_enabled!=0) {
        const Vec3* g=nullptr;
        if((s.flags&0x18fcu)==0) { g=&in.gravity; d.gravity_source="gravity"; }
        else if((s.flags&0x10a8u)==0) { g=&in.wgravity; d.gravity_source="wgravity"; }
        else d.gravity_source="masked";
        if(g) {
            d.effective_force.x=d.effective_force.x+g->x;
            d.effective_force.z=d.effective_force.z+g->z;
            d.effective_force.y=d.effective_force.y+g->y;
        }
    }
    const float dt2=in.dt*in.dt;
    const float la=dt2*d.linear_damping_factor,lb=in.dt*d.linear_damping_factor;
    integrate(s.position.x,s.linear_velocity.x,d.effective_force.x,in.dt,la,lb,d.linear_damping_factor);
    integrate(s.position.y,s.linear_velocity.y,d.effective_force.y,in.dt,la,lb,d.linear_damping_factor);
    integrate(s.position.z,s.linear_velocity.z,d.effective_force.z,in.dt,la,lb,d.linear_damping_factor);
    d.angular_damping_factor=std::pow(p.angular_damping,in.dt);
    const float aa=dt2*d.angular_damping_factor,ab=in.dt*d.angular_damping_factor;
    integrate(s.angles.x,s.angular_velocity.x,s.angular_force.x,in.dt,aa,ab,d.angular_damping_factor);
    integrate(s.angles.y,s.angular_velocity.y,s.angular_force.y,in.dt,aa,ab,d.angular_damping_factor);
    integrate(s.angles.z,s.angular_velocity.z,s.angular_force.z,in.dt,aa,ab,d.angular_damping_factor);
    d.preconstraint_angles=s.angles;
    constexpr float pi=0x1.921fb6p+1f,tau=0x1.921fb6p+2f;
    d.comparison_target=s.target_heading;
    d.heading_branch="disabled";
    if(s.flags&0x100u) {
        const float delta=s.target_heading-s.angles.x;
        if(delta>pi) d.comparison_target=s.target_heading-tau;
        else if(delta<-pi) d.comparison_target=s.target_heading+tau;
        d.heading_branch="no_crossing";
        const bool positive=s.angular_force.x>0.0f&&s.angles.x>d.comparison_target;
        const bool negative=s.angular_force.x<0.0f&&s.angles.x<d.comparison_target;
        if(positive||negative) {
            s.angles.x=s.target_heading;
            s.angular_force.x=0.0f;
            s.angular_velocity.x=0.0f;
            d.heading_branch=positive?"positive_snap":"negative_snap";
        } else if(s.angular_force.x==0.0f) d.heading_branch="zero_force";
    }
    s.angles.x=std::fmod(s.angles.x,tau);
    constexpr float pitch_limit=0x1.8f905ap+0f; // original bits 0x3fc7c82d
    if(in.committed.flags&0x10a8u) {
        s.angles.y=in.committed.pitch; d.pitch_branch="committed_restore";
    } else if(in.committed.flags&0x854u) {
        if(s.angles.y<-pitch_limit) { s.angles.y=-pitch_limit; d.pitch_branch="environment_clamp_low"; }
        else if(s.angles.y>pitch_limit) { s.angles.y=pitch_limit; d.pitch_branch="environment_clamp_high"; }
        else d.pitch_branch="environment_keep";
    } else {
        d.pitch_branch="configured_keep";
        if(s.angles.y<p.pitch_minimum && s.angles.y<in.committed.pitch) {
            s.angles.y=in.committed.pitch; d.pitch_branch="configured_restore_low";
        } else if(s.angles.y>p.pitch_maximum && s.angles.y>in.committed.pitch) {
            s.angles.y=in.committed.pitch; d.pitch_branch="configured_restore_high";
        }
    }
    s.angles.z=0.0f;
    if(!finite(s)||!finite(d.effective_force)||!finite(d.preconstraint_angles)
        ||!std::isfinite(d.linear_damping_factor)||!std::isfinite(d.angular_damping_factor)
        ||!std::isfinite(d.comparison_target)) { r.error="nonfinite_physics_output"; return r; }
    r.valid=true;
    return r;
}
} // namespace eqoa_walk_physics
#endif
