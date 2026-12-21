#ifndef EQOA_CAMERA_VIEW_HPP
#define EQOA_CAMERA_VIEW_HPP
// Authored finite argument selection; no effects, scene lookup, axes or matrices.
#include "../camera_state/camera_state.hpp"
#include <cmath>
#include <cstdint>
#include <cstring>
namespace eqoa_camera_view {
using Vec3=eqoa_camera::Vec3;
inline bool bounded(float f){return std::isfinite(f)&&std::fabs(f)<=1000000.0f;}
inline bool vector_valid(Vec3 v){return bounded(v.x)&&bounded(v.y)&&bounded(v.z);}
inline float word_float(std::uint32_t word){float f;std::memcpy(&f,&word,sizeof(f));return f;}
struct PrepassInput {int mode;Vec3 camera,anchor;float prior_heading;};
struct PrepassResult {bool valid=false,performed=false;const char* error=nullptr;const char* math_path=nullptr;Vec3 delta{};float heading=0;};
inline PrepassResult prepass(const PrepassInput& s){
    PrepassResult r;
    if(s.mode<0||s.mode>3||!vector_valid(s.camera)||!vector_valid(s.anchor)||!bounded(s.prior_heading)){
        r.error="invalid_prepass_input";return r;
    }
    r.heading=s.prior_heading;
    if(s.mode!=3){r.valid=true;r.math_path="mode_inactive";return r;}
    r.delta={s.camera.x-s.anchor.x,0.0f,s.camera.z-s.anchor.z};
    if(r.delta.x==0.0f&&r.delta.z==0.0f){r.error="unsupported_zero_horizontal";return r;}
    if(r.delta.x==0.0f){
        // Selected original atan2 core's finite axis branch uses pi_hi, not physics pi.
        if(r.delta.z<0.0f){r.heading=word_float((std::signbit(r.delta.x)?0x80000000u:0u)|0x40490fdau);r.math_path="original_negative_z_axis";}
        else {r.heading=r.delta.x;r.math_path="signed_zero_positive_z_axis";}
    } else {
        r.heading=std::atan2(r.delta.x,r.delta.z);r.math_path="host_atan2f";
    }
    if(!std::isfinite(r.heading)){r.error="nonfinite_heading";return r;}
    r.valid=true;r.performed=true;return r;
}
struct Projection {float near_value,far_value,fov,aspect;};
struct ViewInput {
    int mode;Vec3 camera,anchor;float walk_heading,walk_pitch,dynamic_vertical,view_height,look_height;
    std::int32_t flags;Vec3 effected_origin,effected_direction;float injected_far;Projection projection;
};
struct ViewResult {
    bool valid=false;const char* error=nullptr;Vec3 base_origin{},base_direction{},view_origin{},view_direction{};
    bool requests_far=false;Vec3 far_query_origin{};Projection selected_projection{};
};
inline ViewResult select_view(const ViewInput& s){
    ViewResult r;
    const float fields[]={s.walk_heading,s.walk_pitch,s.dynamic_vertical,s.view_height,s.look_height,s.injected_far,
        s.projection.near_value,s.projection.far_value,s.projection.fov,s.projection.aspect};
    if(s.mode<0||s.mode>3||!vector_valid(s.camera)||!vector_valid(s.anchor)
       ||!vector_valid(s.effected_origin)||!vector_valid(s.effected_direction)){r.error="invalid_view_input";return r;}
    for(float f:fields)if(!bounded(f)){r.error="invalid_view_input";return r;}
    if(s.mode==0){
        r.base_origin={s.anchor.x,s.anchor.y+s.view_height,s.anchor.z};
        r.base_direction=eqoa_camera::hpr(s.walk_heading,s.walk_pitch);
    } else if(s.mode==2){
        r.base_origin=s.camera;r.base_direction=eqoa_camera::hpr(s.walk_heading,s.walk_pitch);
    } else {
        r.base_origin=s.camera;
        r.base_direction={s.anchor.x-s.camera.x,((s.anchor.y+s.dynamic_vertical)+s.look_height)-s.camera.y,s.anchor.z-s.camera.z};
    }
    // Explicit externally supplied Apply output; no effect calculation or state is run.
    r.view_origin=s.effected_origin;r.view_direction=s.effected_direction;r.selected_projection=s.projection;
    r.requests_far=s.flags!=0;
    if(r.requests_far){r.far_query_origin=r.base_origin;r.selected_projection.far_value=s.injected_far;}
    r.valid=true;return r;
}
} // namespace eqoa_camera_view
#endif
