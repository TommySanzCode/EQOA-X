#ifndef EQOA_ROOM_INPUT_UPDATE_HPP
#define EQOA_ROOM_INPUT_UPDATE_HPP
#include "../player_input/input.hpp"
#include "../room_environment_link/target_camera_update.hpp"
namespace eqoa_room_input {
namespace input=eqoa_player_input;
namespace room=eqoa_room_update;
struct Rates {float orbit,radial;};
struct Result {input::Completion routing;room::FrameResult frame{};bool process_called=false;};
inline input::CameraInput project(const room::Camera& c,Rates rates){
    return {std::uint32_t(c.configuration.mode),{c.current.force.x,c.current.force.y,c.current.force.z},c.current.radial.z,rates.orbit,rates.radial};
}
inline void write(room::Camera& c,const input::CameraInput& p){
    c.configuration.mode=std::int32_t(p.mode);c.current.force={p.force.x,p.force.y,p.force.z};c.current.radial.z=p.radial_force;
}
// Rules owns the explicit blocking and view-relative services; no inactive
// service is synthesized here. BeforeProcess is read-only: it must not mutate
// supplied state, retain mutable aliases or reenter the update while observing.
// Scene/effects/clock ownership is unchanged from the sealed room update.
template<class Rules,class Work,class WalkObserver,class Queries,class Effects,class CameraObserver,class BeforeProcess>
struct Services {
    room::Camera& camera;Rules& rules;Work& work;WalkObserver& wi;Queries& queries;Effects& effects;CameraObserver& ci;BeforeProcess& before;
    std::int64_t walk_time,camera_time;Result& result;
    input::Call blocked(input::Walk& w,input::CameraInput& c,input::Controls& controls){return rules.blocked(w,c,controls);}
    input::Call view_relative(input::Walk& w,input::CameraInput& c,input::Controls& controls,bool only,const input::Vec3& view,float a,float b){return rules.view_relative(w,c,controls,only,view,a,b);}
    input::Call process(input::Walk& w,input::CameraInput& c,input::Controls& controls,int flags){
        before(w,c,controls,flags);write(camera,c);result.process_called=true;
        result.frame=room::update(w,camera,walk_time,camera_time,flags,work,wi,queries,effects,ci);
        // Keep the accepted prefix if a scene/effects boundary is unsupported.
        c=eqoa_room_input::project(camera,Rates{c.orbit_rate,c.radial_rate});return {result.frame.supported,0};
    }
};
template<class Rules,class Work,class WalkObserver,class Queries,class Effects,class CameraObserver,class BeforeProcess,class InputObserver>
Result advance(input::Walk& w,room::Camera& c,Rates& rates,input::Controls& controls,const input::Intent& intent,const input::Vec3& view,
    std::int64_t walk_time,std::int64_t camera_time,Rules& rules,Work& work,WalkObserver& wi,Queries& queries,Effects& effects,CameraObserver& ci,BeforeProcess& before,InputObserver& observe){
    auto projection=project(c,rates);Result result{};
    Services<Rules,Work,WalkObserver,Queries,Effects,CameraObserver,BeforeProcess> services{c,rules,work,wi,queries,effects,ci,before,walk_time,camera_time,result};
    result.routing=input::route(w,projection,controls,intent,view,services,observe);
    write(c,projection);rates={projection.orbit_rate,projection.radial_rate};return result;
}
}
#endif
