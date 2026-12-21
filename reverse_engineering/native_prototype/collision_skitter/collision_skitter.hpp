#ifndef EQOA_COLLISION_SKITTER_HPP
#define EQOA_COLLISION_SKITTER_HPP
#include <cmath>
#include <cstdint>
#include <cstddef>
#include <limits>
// Authored finite VICollRay prefix and Skitter reconstruction. No scene query.
// Original SUPPORT analysis addresses: Init 83c7a8, Skitter 83ca40, Precalc 83cd68.
// Require disabled fast math and floating-point contraction.
namespace eqoa_collision_skitter {
static_assert(sizeof(float)==4&&std::numeric_limits<float>::is_iec559,"binary32 required");
struct Vec3 {float x,y,z;};
struct Ray {
    Vec3 start,end,delta,current_direction;
    float length,inverse_length;
    Vec3 reference_direction;
    float hit_time;
    std::int32_t tag;
    Vec3 normal;
};
struct Input {Ray state;Vec3 bias;};
struct Normalization {float squared_magnitude,magnitude,reciprocal;bool normalized;};
struct Diagnostics {
    const char* branch;
    float normal_dot,tangent_dot,bias_dot,travel_dot,remaining;
    Vec3 normal_projected,normal_unit,tangent_projected,tangent_unit;
    Vec3 biased_direction,biased_unit,final_direction,hit_point;
    Normalization normal_normalization,tangent_normalization,biased_normalization,precalc;
};
struct Result {bool valid;const char* error;bool skittered;Ray state;Diagnostics diagnostics;};
static_assert(sizeof(Ray)==88&&sizeof(Input)==100,"ray prefix layout");
static_assert(offsetof(Ray,length)==0x30&&offsetof(Ray,inverse_length)==0x34
              &&offsetof(Ray,reference_direction)==0x38&&offsetof(Ray,hit_time)==0x44
              &&offsetof(Ray,tag)==0x48&&offsetof(Ray,normal)==0x4c,"ray offsets");
inline bool finite(Vec3 v){return std::isfinite(v.x)&&std::isfinite(v.y)&&std::isfinite(v.z);}
inline bool bounded(float v){return std::isfinite(v)&&std::fabs(v)<=1000000.0f;}
inline bool bounded(Vec3 v){return bounded(v.x)&&bounded(v.y)&&bounded(v.z);}
inline bool finite(const Ray& r){return finite(r.start)&&finite(r.end)&&finite(r.delta)&&finite(r.current_direction)
    &&finite(r.reference_direction)&&finite(r.normal)&&std::isfinite(r.length)&&std::isfinite(r.inverse_length)&&std::isfinite(r.hit_time);}
inline bool bounded(const Ray& r){return bounded(r.start)&&bounded(r.end)&&bounded(r.delta)&&bounded(r.current_direction)
    &&bounded(r.reference_direction)&&bounded(r.normal)&&bounded(r.length)&&bounded(r.inverse_length)&&bounded(r.hit_time)
    &&r.length>=0.0f&&r.inverse_length>=0.0f;}
inline float dot(Vec3 a,Vec3 b){return ((a.x*b.x)+(a.y*b.y))+(a.z*b.z);}
inline Vec3 add_scaled(Vec3 a,Vec3 b,float scale){return {a.x+b.x*scale,a.y+b.y*scale,a.z+b.z*scale};}
inline bool finite(const Normalization& n){return std::isfinite(n.squared_magnitude)&&std::isfinite(n.magnitude)&&std::isfinite(n.reciprocal);}
inline Normalization normalize(Vec3& v){
    Normalization n{};n.squared_magnitude=dot(v,v);
    if(n.squared_magnitude==0.0f)return n;
    n.magnitude=std::sqrt(n.squared_magnitude);n.reciprocal=1.0f/n.magnitude;
    v.x=v.x*n.reciprocal;v.z=v.z*n.reciprocal;v.y=v.y*n.reciprocal;
    n.normalized=true;return n;
}
inline Normalization precalculate(Ray& r){
    r.delta={r.end.x-r.start.x,r.end.y-r.start.y,r.end.z-r.start.z};
    r.current_direction=r.delta;
    Normalization n{};n.squared_magnitude=dot(r.current_direction,r.current_direction);
    n.magnitude=std::sqrt(n.squared_magnitude);r.length=n.magnitude;
    if(r.length==0.0f)r.inverse_length=0.0f;
    else {
        r.inverse_length=1.0f/r.length;n.reciprocal=r.inverse_length;n.normalized=true;
        r.current_direction.x=r.current_direction.x*r.inverse_length;
        r.current_direction.y=r.current_direction.y*r.inverse_length;
        r.current_direction.z=r.current_direction.z*r.inverse_length;
    }
    return n;
}
inline Result initialize(Vec3 start,Vec3 end){
    Result r{};
    if(!bounded(start)||!bounded(end)){r.error="invalid_init_input";return r;}
    r.state.start=start;r.state.end=end;r.diagnostics.precalc=precalculate(r.state);
    r.state.reference_direction=r.state.current_direction;
    r.state.hit_time=1.0f;r.state.tag=-1;r.state.normal={0.0f,0.0f,0.0f};
    if(!finite(r.state)||!finite(r.diagnostics.precalc)){r.error="nonfinite_init_output";return r;}
    r.diagnostics.branch="initialized";r.valid=true;return r;
}
inline Result skitter(const Input& in){
    Result r{};
    if(!bounded(in.state)||!bounded(in.bias)){r.error="invalid_skitter_input";return r;}
    r.state=in.state;Diagnostics& d=r.diagnostics;
    // Every ordinary failure below retains the complete supplied ray prefix.
    if(!(in.state.hit_time<1.0f)){d.branch="no_hit";r.valid=true;return r;}
    d.normal_dot=dot(in.bias,in.state.normal);
    d.normal_projected=add_scaled(in.state.normal,in.bias,-d.normal_dot);
    d.normal_unit=d.normal_projected;d.normal_normalization=normalize(d.normal_unit);
    if(!finite(d.normal_unit)||!finite(d.normal_normalization)){r.error="nonfinite_skitter_math";return r;}
    if(!d.normal_normalization.normalized){d.branch="normal_zero";r.valid=true;return r;}
    d.tangent_dot=dot(d.normal_unit,in.state.reference_direction);
    d.tangent_projected=add_scaled(in.state.reference_direction,d.normal_unit,-d.tangent_dot);
    d.tangent_unit=d.tangent_projected;d.tangent_normalization=normalize(d.tangent_unit);
    if(!finite(d.tangent_unit)||!finite(d.tangent_normalization)){r.error="nonfinite_skitter_math";return r;}
    if(!d.tangent_normalization.normalized){d.branch="tangent_zero";r.valid=true;return r;}
    constexpr float normal_bias=0x1.47ae14p-7f; // original bits 0x3c23d70a
    d.biased_direction=add_scaled(d.tangent_unit,d.normal_unit,normal_bias);
    d.biased_unit=d.biased_direction;d.biased_normalization=normalize(d.biased_unit);
    if(!finite(d.biased_unit)||!finite(d.biased_normalization)){r.error="nonfinite_skitter_math";return r;}
    if(!d.biased_normalization.normalized){d.branch="biased_zero";r.valid=true;return r;}
    d.bias_dot=dot(in.bias,d.biased_unit);
    d.final_direction=add_scaled(d.biased_unit,in.bias,-d.bias_dot);
    // There is deliberately no fourth normalization after bias removal.
    d.travel_dot=dot(d.final_direction,in.state.reference_direction);
    d.remaining=((1.0f-in.state.hit_time)*d.travel_dot)*in.state.length;
    if(!finite(d.final_direction)||!std::isfinite(d.remaining)){r.error="nonfinite_skitter_math";return r;}
    if(!(d.remaining>0.0f)){d.branch="nonpositive_remaining";r.valid=true;return r;}
    d.hit_point={in.state.delta.x*in.state.hit_time+in.state.start.x,
                 in.state.delta.y*in.state.hit_time+in.state.start.y,
                 in.state.delta.z*in.state.hit_time+in.state.start.z};
    r.state.start=d.hit_point;
    r.state.end={d.final_direction.x*d.remaining+d.hit_point.x,
                 d.final_direction.y*d.remaining+d.hit_point.y,
                 d.final_direction.z*d.remaining+d.hit_point.z};
    d.precalc=precalculate(r.state);
    r.state.hit_time=1.0f;r.state.tag=-1;r.state.normal={0.0f,0.0f,0.0f};
    // Precalc returning zero or quantized coincident endpoints does not cancel
    // source success. The initial reference direction is never replaced here.
    if(!finite(r.state)||!finite(d.precalc)){r.error="nonfinite_skitter_output";return r;}
    d.branch="redirected";r.skittered=true;r.valid=true;return r;
}
} // namespace eqoa_collision_skitter
#endif
