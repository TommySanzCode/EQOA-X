#ifndef EQOA_PLAYER_INPUT_HPP
#define EQOA_PLAYER_INPUT_HPP
#include "../movement_commands/commands.hpp"
#include <cstdint>
#include <cstring>
namespace eqoa_player_input {
namespace commands=eqoa_movement_commands;
using Walk=eqoa_movement_commit::WalkWords;
using Vec3=eqoa_movement_fit::Vec3;
// Original VIPad::ScaleStick, including byte masking, asymmetric 88..167
// positive-zero dead band and the exact binary32 multiplication constant.
inline float scale_stick(std::uint32_t raw) {
    const unsigned byte=raw&255u;
    std::uint32_t word=0x3c3a2e8cu;float factor;std::memcpy(&factor,&word,4);
    if(byte<88)return float(88-byte)*(-factor);
    if(byte<168)return 0.0f;
    return float(byte-167)*factor;
}
// Authored projection of the original VIWalkCamera fields +27c, +1c4..1cc,
// +1d8, +1f0 and +1f4; these are distinct from inherited WalkWords.
struct CameraInput {std::uint32_t mode;Vec3 force;float radial_force,orbit_rate,radial_rate;};
struct Controls {std::uint32_t movement_enabled,movement_locked,rotation_enabled;std::uint8_t invert_orbit;};
struct Intent {float forward,side,orbit,pitch,turn,target_heading;bool walk_only,has_target;};
struct Call {bool supported;std::int32_t value;};
enum class Completion {Complete,UnsupportedInput,UnsupportedService,UnsupportedCommand};
inline bool camera_numerical(const CameraInput& c) {
    return commands::numerical(c.force.x)&&commands::numerical(c.force.y)&&commands::numerical(c.force.z)&&
        commands::numerical(c.radial_force)&&commands::numerical(c.orbit_rate)&&commands::numerical(c.radial_rate);
}
inline bool under_liquid(const Walk& w){const auto f=w.u(0xf8);return (f&0x854u)&&!(f&0x10a8u);}
inline bool at_liquid_surface(const Walk& w){return (w.u(0xf8)&0x10a8u)!=0;}
inline void orbit_right(CameraInput& c,float amount){
    if(c.mode!=1&&c.mode!=3)return;
    amount=commands::clamp(amount,-1.0f,1.0f);
    const float x=0.0f+c.orbit_rate,y=0.0f+c.orbit_rate*0.0f,z=0.0f+c.orbit_rate*0.0f;
    c.force.x=c.force.x+x*amount;c.force.y=c.force.y+y*amount;c.force.z=c.force.z+z*amount;
}
inline void orbit_in(CameraInput& c,float amount){
    if(c.mode!=1&&c.mode!=3)return;
    const float factor=amount < -1.0f ? 1.0f : amount > 1.0f ? -1.0f : -amount;
    c.radial_force=c.radial_force+c.radial_rate*factor;
}
struct IgnoreCalls {void operator()(std::uint32_t,float,float)const{}};
// Complete CLIENT [0x40ff4c,0x410138) control-flow slice. The intent is already
// resolved by earlier assist/manual-camera logic, not a physical pad report.
// Services must not reenter or mutate the immutable intent/view vector.
// blocked(w,c,controls), view_relative(w,c,controls,walk_only,view,a,b), and
// process(w,c,controls,1) expose unrecovered services explicitly. Ordinary
// returns from view_relative/process are ignored; unsupported stops the prefix.
// Observer is read-only and reports original call entry/semantic float args.
template<class Services,class Observer>
Completion route(Walk& w,CameraInput& c,Controls& controls,const Intent& intent,const Vec3& view,Services& services,Observer& observe){
    if(!commands::numerical(intent.forward)||!commands::numerical(intent.side)||!commands::numerical(intent.orbit)||
       !commands::numerical(intent.pitch)||!commands::numerical(intent.turn)||!commands::numerical(intent.target_heading)||!camera_numerical(c))return Completion::UnsupportedInput;
    float forward=intent.forward,side=intent.side,orbit=intent.orbit,pitch=intent.pitch,turn=intent.turn;
    if(!controls.movement_enabled||controls.movement_locked){side=0.0f;forward=0.0f;}
    if(!controls.rotation_enabled){orbit=0.0f;pitch=0.0f;turn=0.0f;}
    observe(0x428b08,0,0);const auto blocked=services.blocked(w,c,controls);
    if(!blocked.supported)return Completion::UnsupportedService;
    const auto mode=c.mode;
    if(blocked.value){side=0.0f;orbit=0.0f;forward=0.0f;pitch=0.0f;turn=0.0f;}
    auto apply=[&](commands::Command command,std::uint32_t entry,float a,float b=0.0f){
        observe(entry,a,b);return commands::apply(w,command,a,b)==commands::Completion::Complete;
    };
    auto in=[&](){observe(0x89f7d0,-pitch,0);if(!camera_numerical(c))return false;orbit_in(c,-pitch);return true;};
    auto right=[&](){const float amount=controls.invert_orbit?orbit:-orbit;observe(0x89f6c0,amount,0);if(!camera_numerical(c))return false;orbit_right(c,amount);return true;};
    if(mode==0||mode==2||mode==1){
        if(!apply(intent.walk_only?commands::Command::Walk:commands::Command::Move,intent.walk_only?0x8a1280:0x8a16f8,forward,side))return Completion::UnsupportedCommand;
        if(!apply(commands::Command::TurnLeft,0x8a1d68,turn))return Completion::UnsupportedCommand;
        if(mode==1){if(!in()||!right())return Completion::UnsupportedInput;}
        else if(!apply(commands::Command::PitchDown,0x8a1e50,pitch))return Completion::UnsupportedCommand;
    }else if(mode==3){
        observe(intent.walk_only?0x8a19b8:0x8a1788,forward,side);
        if(!services.view_relative(w,c,controls,intent.walk_only,view,forward,side).supported)return Completion::UnsupportedService;
        if(intent.has_target&&!apply(commands::Command::SetTargetHeading,0x8a1c80,intent.target_heading))return Completion::UnsupportedCommand;
        observe(0x8a2028,0,0);bool liquid=under_liquid(w);
        if(!liquid){observe(0x8a2050,0,0);liquid=at_liquid_surface(w);}
        if(liquid){if(!apply(commands::Command::SwimUp,0x8a1bc0,-pitch))return Completion::UnsupportedCommand;}
        else if(!in())return Completion::UnsupportedInput;
        if(!right())return Completion::UnsupportedInput;
    }
    observe(0x89e6d0,0,0);
    if(!services.process(w,c,controls,1).supported)return Completion::UnsupportedService;
    return Completion::Complete;
}
}
#endif
