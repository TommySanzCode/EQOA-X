#ifndef EQOA_CAMERA_PHYSICS_HPP
#define EQOA_CAMERA_PHYSICS_HPP
// Authored single-step finite kernel from SUPPORT UpdateCameraPhysics0x0089ea58.
// No clock, state commit, input sampling, scene query, camera view or original execution.
#include <cmath>
#include <cstdint>

namespace eqoa_camera_dynamics {
struct State {
    std::uint32_t flags,walk_flags;
    float heading,pitch,third_angle;
    float velocity_h,velocity_p,velocity_r,force_h,force_p,force_r;
    float distance,velocity_d,force_d,target_heading,target_pitch;
};
struct Parameters {
    float angular_damping,radial_damping,minimum,maximum,intermediate;
    float angular_rate,radial_rate,dt;
};
struct PhysicsResult {bool valid;const char* error;State state;};
inline bool bounded(float v){return std::isfinite(v)&&std::fabs(v)<=1000000.0f;}
inline bool valid_state(const State& s){
    const float values[]={s.heading,s.pitch,s.third_angle,s.velocity_h,s.velocity_p,s.velocity_r,
                          s.force_h,s.force_p,s.force_r,s.distance,s.velocity_d,s.force_d,s.target_heading,s.target_pitch};
    for(float v:values)if(!bounded(v))return false;
    return true;
}
inline bool valid_parameters(const Parameters& p){
    const float values[]={p.angular_damping,p.radial_damping,p.minimum,p.maximum,p.intermediate,p.angular_rate,p.radial_rate,p.dt};
    for(float v:values)if(!bounded(v))return false;
    return p.dt>=0.0f&&p.dt<=1.0f&&p.angular_damping>0.0f&&p.angular_damping<=1.0f
        &&p.radial_damping>0.0f&&p.radial_damping<=1.0f&&p.minimum>=0.0f&&p.maximum>=p.minimum
        &&p.intermediate>=0.0f&&p.angular_rate>=0.0f&&p.radial_rate>=0.0f;
}
inline bool finite_state(const State& s){
    const float values[]={s.heading,s.pitch,s.third_angle,s.velocity_h,s.velocity_p,s.velocity_r,
                          s.force_h,s.force_p,s.force_r,s.distance,s.velocity_d,s.force_d,s.target_heading,s.target_pitch};
    for(float v:values)if(!std::isfinite(v))return false;
    return true;
}
inline PhysicsResult update_physics(const State& input,const Parameters& p){
    PhysicsResult result{false,nullptr,input};
    if(!valid_state(input)||!valid_parameters(p)){result.error="invalid_parameters";return result;}
    State& s=result.state;const float t=p.dt;
    // 0x89ea88..0x89eb1c: retain old velocity and both separately rounded position terms.
    const float ka=std::pow(p.angular_damping,t);
    const float qh=s.force_h*t;
    const float heading_velocity_term=(s.velocity_h*t)*ka;
    const float heading_acceleration_term=(qh*t)*ka;
    s.velocity_h=s.velocity_h+qh;
    s.heading=(s.heading+heading_acceleration_term)+heading_velocity_term;
    s.velocity_p=s.velocity_p+s.force_p*t;
    s.velocity_r=s.velocity_r+s.force_r*t;
    s.velocity_h=s.velocity_h*ka;
    s.velocity_p=s.velocity_p*0.0f;
    s.velocity_r=s.velocity_r*0.0f;
    // 0x89eb30..0x89ec20: adjusted target is local, ascending strict / descending inclusive.
    const float pi=3.1415927f,tau=6.2831855f;
    if((s.flags&1u)!=0){
        float target=s.target_heading;const float difference=target-s.heading;
        if(pi<difference)target=target-tau;
        else if(difference<-pi)target=target+tau;
        bool finish=false;
        if(s.heading<target){s.heading=s.heading+p.angular_rate*t;finish=target<s.heading;}
        else if(target<=s.heading){s.heading=s.heading-p.angular_rate*t;finish=s.heading<=target;}
        if(finish){s.heading=target;s.flags&=~1u;s.walk_flags&=~0x200u;}
    }
    s.heading=std::fmod(s.heading,tau);
    // 0x89ec48..0x89ecb4: no general pitch integration, wrapping or clamping.
    if((s.flags&8u)!=0){
        bool finish=false;
        if(s.pitch<s.target_pitch){s.pitch=s.pitch+p.angular_rate*t;finish=s.target_pitch<s.pitch;}
        else if(s.target_pitch<=s.pitch){s.pitch=s.pitch-p.angular_rate*t;finish=s.pitch<=s.target_pitch;}
        if(finish){s.pitch=s.target_pitch;s.flags&=~8u;}
    }
    // 0x89ecc4..0x89ed08: radial force precedes requests and final range selection.
    const float kr=std::pow(p.radial_damping,t);
    const float qd=s.force_d*t;
    const float distance_velocity_term=(s.velocity_d*t)*kr;
    const float distance_acceleration_term=(qd*t)*kr;
    s.velocity_d=(s.velocity_d+qd)*kr;
    s.distance=(s.distance+distance_acceleration_term)+distance_velocity_term;
    if((s.flags&2u)!=0){
        s.distance=s.distance-p.radial_rate*t;
        if(s.distance<=p.minimum)s.flags&=~2u;
    } else if((s.flags&4u)!=0){
        s.distance=s.distance-p.radial_rate*t;
        if(s.distance<=p.intermediate){s.distance=p.intermediate;s.flags&=~4u;}
    }
    // Finite ordered min/max domain only; neither velocity nor force is cleared.
    if(s.distance<p.minimum)s.distance=p.minimum;
    if(p.maximum<s.distance)s.distance=p.maximum;
    if(!finite_state(s)){result.error="nonfinite_output";return result;}
    result.valid=true;return result;
}
} // namespace eqoa_camera_dynamics
#endif
