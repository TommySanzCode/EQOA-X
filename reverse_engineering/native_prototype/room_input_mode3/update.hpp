#ifndef EQOA_ROOM_MODE3_UPDATE_HPP
#define EQOA_ROOM_MODE3_UPDATE_HPP
#include "../room_input/update.hpp"
#include "camera_update.hpp"
namespace eqoa_room_input_mode3 {
namespace input=eqoa_player_input;namespace room=eqoa_room_update;
using Rates=eqoa_room_input::Rates;using Result=eqoa_room_input::Result;
using eqoa_room_input::project;using eqoa_room_input::write;
// Blocking is still an explicit original service boundary. ViewRelative now
// executes the frozen recovered commands and original finite HPR math. Runtime
// belongs to this logical original process; it is shared with camera prepass.
template<class Blocking>struct Rules {
    Blocking& blocking;math::Runtime& runtime;unsigned relative_calls=0;
    input::Call blocked(input::Walk& w,input::CameraInput& c,input::Controls& controls){return blocking.blocked(w,c,controls);}
    input::Call view_relative(input::Walk& w,input::CameraInput&,input::Controls&,bool only,const input::Vec3& view,float a,float b){
        ++relative_calls;math::Service heading{runtime};
        const auto result=eqoa_view_relative::apply(w,only,view,a,b,heading);
        // The original routing caller ignores the method's logical return.
        return {result==eqoa_view_relative::Completion::Complete,0};
    }
};
template<class Blocking,class Work,class WalkObserver,class Queries,class Effects,class CameraObserver,class BeforeProcess>
struct Services {
    room::Camera& camera;Rules<Blocking>& rules;Work& work;WalkObserver& wi;Queries& queries;Effects& effects;CameraObserver& ci;BeforeProcess& before;
    std::int64_t walk_time,camera_time;Result& result;
    input::Call blocked(input::Walk& w,input::CameraInput& c,input::Controls& controls){return rules.blocked(w,c,controls);}
    input::Call view_relative(input::Walk& w,input::CameraInput& c,input::Controls& controls,bool only,const input::Vec3& view,float a,float b){return rules.view_relative(w,c,controls,only,view,a,b);}
    input::Call process(input::Walk& w,input::CameraInput& c,input::Controls& controls,int flags){
        before(w,c,controls,flags);write(camera,c);result.process_called=true;
        result.frame=room::update_original_heading(rules.runtime,w,camera,walk_time,camera_time,flags,work,wi,queries,effects,ci);
        c=eqoa_room_input::project(camera,Rates{c.orbit_rate,c.radial_rate});return {result.frame.supported,0};
    }
};
// BeforeProcess and observers are read-only: no mutation, retained aliases or
// reentry. Retain the completed prefix on an unsupported service, as room_input.
template<class Blocking,class Work,class WalkObserver,class Queries,class Effects,class CameraObserver,class BeforeProcess,class InputObserver>
Result advance(input::Walk& w,room::Camera& c,Rates& rates,input::Controls& controls,const input::Intent& intent,const input::Vec3& view,
    std::int64_t walk_time,std::int64_t camera_time,Rules<Blocking>& rules,Work& work,WalkObserver& wi,Queries& queries,Effects& effects,CameraObserver& ci,BeforeProcess& before,InputObserver& observe){
    auto projection=project(c,rates);Result result{};
    Services<Blocking,Work,WalkObserver,Queries,Effects,CameraObserver,BeforeProcess> services{c,rules,work,wi,queries,effects,ci,before,walk_time,camera_time,result};
    result.routing=input::route(w,projection,controls,intent,view,services,observe);
    write(c,projection);rates={projection.orbit_rate,projection.radial_rate};return result;
}
}
#endif
