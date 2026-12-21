#ifndef EQOA_WALK_ORIENTATION_HPP
#define EQOA_WALK_ORIENTATION_HPP
// Authored finite diagnostics from the recovered walk orientation contract.
// No walk physics, scene queries, actor motion, timing, commit or view integration.
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
namespace eqoa_walk_orientation {
static_assert(sizeof(float)==4 && std::numeric_limits<float>::is_iec559,"Requires binary32");
struct Vec3 {float x=0,y=0,z=0;};
inline bool bounded(float v){return std::isfinite(v)&&std::fabs(v)<=1000000.0f;}
inline bool finite(Vec3 v){return std::isfinite(v.x)&&std::isfinite(v.y)&&std::isfinite(v.z);}
inline float word_float(std::uint32_t word){float v;std::memcpy(&v,&word,sizeof(v));return v;}
struct PitchInput {
    std::uint32_t flags=0;
    float current=0,committed=0,minimum=0,maximum=0,rate=0,dt=0;
};
struct PitchResult {
    bool valid=false;const char* error=nullptr;
    std::uint32_t flags=0;float pitch=0,target=0,delta=0,step=0;
    const char* target_source=nullptr;const char* branch=nullptr;
};
inline PitchResult auto_pitch(const PitchInput& s){
    PitchResult r;
    const float values[]={s.current,s.committed,s.minimum,s.maximum,s.rate,s.dt};
    for(float v:values)if(!bounded(v)){r.error="invalid_pitch_input";return r;}
    if(s.minimum>s.maximum||s.rate<0.0f||s.dt<0.0f||s.dt>1.0f){r.error="invalid_pitch_input";return r;}
    r.flags=s.flags;
    if(s.flags&0x10a8u){r.target=word_float(0xbdb2b8c2u);r.target_source="environment_constant";}
    else if(s.flags&0x854u){r.target=s.current;r.target_source="current_pitch";}
    else {
        // Original ordered comparisons retain current signed zero at equal bounds.
        r.target=s.current;
        if(s.current<s.minimum)r.target=s.minimum;
        if(s.maximum<r.target)r.target=s.maximum;
        r.target_source="range_clamp";
    }
    r.delta=r.target-s.current;
    r.step=s.rate*s.dt;
    if(0.0f<=r.delta){
        if(r.delta<=r.step){r.pitch=r.target;r.branch="ascending_snap";}
        else {r.pitch=s.committed+r.step;r.branch="ascending_step";}
    } else {
        // 0x008a3be8 is literally step<=delta; do not turn this into -step<=delta.
        // This snap branch is unreachable with negative delta and nonnegative step.
        if(r.step<=r.delta){r.pitch=r.target;r.branch="descending_snap";}
        else {r.pitch=s.committed-r.step;r.branch="descending_step";}
    }
    if(!std::isfinite(r.target)||!std::isfinite(r.delta)||!std::isfinite(r.step)||!std::isfinite(r.pitch)){
        r.error="nonfinite_pitch_output";return r;
    }
    r.valid=true;return r;
}
inline Vec3 hpr(float heading,float pitch,float third){
    // Original 0x00816de8 ignores the supplied third angle; keep call order.
    (void)third;
    const float sh=std::sin(heading);
    const float cp_first=std::cos(pitch);
    Vec3 result;result.x=sh*cp_first;
    const float sp=std::sin(pitch);result.y=-sp;
    const float ch=std::cos(heading);
    const float cp_second=std::cos(pitch);result.z=ch*cp_second;
    return result;
}
struct Normalization {
    float squared_magnitude=0,magnitude=0,reciprocal=0;
    bool normalized=false;
};
inline Normalization normalize(Vec3& v){
    // 0x00816c28: q=(x*x+y*y)+z*z; zero leaves all component bits untouched.
    Normalization n;
    const float x2=v.x*v.x,y2=v.y*v.y,z2=v.z*v.z;
    n.squared_magnitude=(x2+y2)+z2;
    if(n.squared_magnitude==0.0f)return n;
    n.magnitude=std::sqrt(n.squared_magnitude);
    n.reciprocal=1.0f/n.magnitude;
    v.x=v.x*n.reciprocal;
    v.z=v.z*n.reciprocal;
    v.y=v.y*n.reciprocal;
    n.normalized=true;return n;
}
struct DirectionInput {float heading=0,pitch=0,third=0;};
struct DirectionResult {
    bool valid=false;const char* error=nullptr;
    Vec3 horizontal{},forward{},side_raw{},side{},vertical{};
    Normalization normalization{};
};
inline DirectionResult update_directions(const DirectionInput& s){
    DirectionResult r;
    if(!bounded(s.heading)||!bounded(s.pitch)||!bounded(s.third)){
        r.error="invalid_direction_input";return r;
    }
    r.horizontal=hpr(s.heading,0.0f,s.third);
    r.forward=hpr(s.heading,s.pitch,s.third);
    const auto& h=r.horizontal;
    // Preserve zero/sign arithmetic from 0x008a3380..0x008a33e8.
    r.side_raw.x=(h.y*0.0f)-h.z;
    r.side_raw.y=((-h.x)*0.0f)+(h.z*0.0f);
    r.side_raw.z=(h.x*1.0f)-(h.y*0.0f);
    r.side=r.side_raw;r.normalization=normalize(r.side);
    const auto& f=r.forward;const auto& b=r.side;
    r.vertical.x=(f.y*b.z)-(f.z*b.y);
    r.vertical.y=((-f.x)*b.z)+(f.z*b.x);
    r.vertical.z=(f.x*b.y)-(f.y*b.x);
    if(!finite(r.horizontal)||!finite(r.forward)||!finite(r.side_raw)||!finite(r.side)||!finite(r.vertical)
       ||!std::isfinite(r.normalization.squared_magnitude)||!std::isfinite(r.normalization.magnitude)
       ||!std::isfinite(r.normalization.reciprocal)){
        r.error="nonfinite_direction_output";return r;
    }
    r.valid=true;return r;
}
} // namespace eqoa_walk_orientation
#endif
