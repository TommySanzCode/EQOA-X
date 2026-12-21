#ifndef EQOA_VIEW_RELATIVE_HPP
#define EQOA_VIEW_RELATIVE_HPP
#include "../movement_commands/commands.hpp"
namespace eqoa_view_relative {
namespace commands=eqoa_movement_commands;
using Walk=eqoa_movement_commit::WalkWords;using Vec3=eqoa_movement_fit::Vec3;
struct HPR {float heading,pitch,roll;};
enum class Completion {Complete,UnsupportedInput,UnsupportedHPR,UnsupportedCommand};
inline void normalize(Vec3& v){
    const float square=(v.x*v.x+v.y*v.y)+v.z*v.z;
    if(square!=0.0f){const float inverse=1.0f/std::sqrt(square);v.x=v.x*inverse;v.z=v.z*inverse;v.y=v.y*inverse;}
}
// Original ViewRelativeWalk/Move with the vector->HPR service explicit. The
// provider receives a separate direction and output; no state alias/reentry or
// mutation is allowed. Force writes precede HPR; unsupported HPR keeps them.
template<class HeadingService>
Completion apply(Walk& state,bool walk_only,const Vec3& view,float forward,float side,HeadingService& hpr){
    if(!commands::numerical(forward)||!commands::numerical(side)||!commands::numerical(view.x)||!commands::numerical(view.y)||!commands::numerical(view.z))return Completion::UnsupportedInput;
    constexpr unsigned fields[]={0x58u,0x5cu,0xbcu,0xe0u,0xe4u,0xe8u,0xecu,0xf0u,0xf4u,0x108u,0x11cu,0x120u,0x124u};
    for(unsigned off:fields)if(!commands::numerical(state.f(off)))return Completion::UnsupportedInput;
    const auto flags=state.u(0xf8);
    if(flags&0x200u)return commands::apply(state,walk_only?commands::Command::Walk:commands::Command::Move,forward,0.0f)==commands::Completion::Complete?Completion::Complete:Completion::UnsupportedCommand;
    if(!(flags&0x18ffu))return Completion::Complete;
    const float magnitude=commands::magnitude2(forward,side);commands::normalize2(forward,side);
    Vec3 facing{view.x,0.0f,view.z};eqoa_view_relative::normalize(facing);
    Vec3 lateral{facing.y*0.0f-facing.z*1.0f,(-facing.x)*0.0f+facing.z*0.0f,facing.x*1.0f-facing.y*0.0f};eqoa_view_relative::normalize(lateral);
    float heading=state.f(0x108);
    if(state.f(0x58)<magnitude){
        const Vec3 direction{facing.x*forward+lateral.x*side,facing.y*forward+lateral.y*side,facing.z*forward+lateral.z*side};
        const float speed=(!walk_only&&state.f(0x5c)<magnitude&&!(state.u(0xf8)&0x3800u))?state.f(0x120):state.f(0x11c);
        state.setf(0xe0,state.f(0xe0)+direction.x*speed);state.setf(0xe4,state.f(0xe4)+direction.y*speed);state.setf(0xe8,state.f(0xe8)+direction.z*speed);
        HPR angles{};if(!hpr(direction,angles)||!commands::numerical(angles.heading))return Completion::UnsupportedHPR;heading=angles.heading;
    }
    return commands::apply(state,commands::Command::SetTargetHeading,heading)==commands::Completion::Complete?Completion::Complete:Completion::UnsupportedCommand;
}
}
#endif
