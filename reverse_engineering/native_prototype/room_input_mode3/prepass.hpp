#ifndef EQOA_ROOM_MODE3_PREPASS_HPP
#define EQOA_ROOM_MODE3_PREPASS_HPP
#include "../heading_math/heading.hpp"
#include "../camera_view/camera_view.hpp"
namespace eqoa_room_input_mode3 {
namespace math=eqoa_heading_math;
inline eqoa_camera_view::PrepassResult prepass(math::Runtime& runtime,const eqoa_camera_view::PrepassInput& input){
    eqoa_camera_view::PrepassResult result;
    if(input.mode<0||input.mode>3||!eqoa_camera_view::vector_valid(input.camera)||!eqoa_camera_view::vector_valid(input.anchor)||!eqoa_camera_view::bounded(input.prior_heading)){
        result.error="invalid_prepass_input";return result;
    }
    result.heading=input.prior_heading;
    if(input.mode!=3){result.valid=true;result.math_path="mode_inactive";return result;}
    result.delta={input.camera.x-input.anchor.x,0.0f,input.camera.z-input.anchor.z};
    math::HPR angles{};
    if(!math::hpr(runtime,{result.delta.x,result.delta.y,result.delta.z},angles)){result.error="unsupported_original_heading_domain";return result;}
    result.heading=angles.heading;result.valid=true;result.performed=true;result.math_path="original_finite_hpr";return result;
}
}
#endif
