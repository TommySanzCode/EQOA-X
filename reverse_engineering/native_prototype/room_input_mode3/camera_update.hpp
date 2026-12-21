#ifndef EQOA_ROOM_MODE3_CAMERA_UPDATE_HPP
#define EQOA_ROOM_MODE3_CAMERA_UPDATE_HPP
#include "prepass.hpp"
#include "../room_environment_link/target_camera_update.hpp"
namespace eqoa_room_update {
template<class Work,class WalkObserver,class Queries,class Effects,class Observer>
FrameResult update_original_heading(eqoa_heading_math::Runtime& runtime,Walk& walk,Camera& c,std::int64_t walk_scene_time,std::int64_t camera_scene_time,
        std::int32_t presentation_flags,Work& work,WalkObserver& walk_observer,Queries& queries,Effects& effects,Observer& observe){
    FrameResult out{};out.walk=process(walk,walk_scene_time,0,work,walk_observer);
    if(!out.walk.supported){out.boundary=out.walk.boundary;return out;}
    out.heading=eqoa_room_input_mode3::prepass(runtime,{c.configuration.mode,c.current.position,camera_vector(walk.v(0xb0)),c.current.angles.x});
    if(!out.heading.valid){out.boundary="unsupported mode-3 heading prepass";return out;}
    if(out.heading.performed)c.current.angles.x=out.heading.heading;
    // Original camera Process reads the inherited +0/+4 timing configuration.
    const auto schedule=dynamic::plan_timing({camera_scene_time,c.current.time,c.committed.time,walk.i(0),walk.i(4)});
    if(!schedule.valid){out.boundary=schedule.error;return out;}
    for(const auto& event:schedule.events){
        observe(event,c,walk);
        if(event.kind==dynamic::EventKind::Effects){if(!effects.update(event.dt).supported){out.boundary="unsupported camera effects update";return out;}}
        else if(event.kind==dynamic::EventKind::ClockSkip||event.kind==dynamic::EventKind::ClockAdvance)c.current.time=event.time;
        else if(event.kind==dynamic::EventKind::Physics){
            auto parameters=c.physics;parameters.dt=event.dt;const auto r=dynamic::update_physics(physics_state(c.current,walk.u(0xf8)),parameters);
            if(!r.valid){out.boundary=r.error;return out;}write_physics(c.current,walk,r.state);++out.camera_steps;
        }else if(event.kind==dynamic::EventKind::Move){
            const auto r=camera::decide_move(project(c,walk),queries);++out.camera_moves;out.camera_queries+=r.query_count;
            if(!r.valid_input||!r.callback_ok||!r.has_position){out.boundary="unsupported camera scene decision";return out;}
            c.current.position=r.position;c.current.flags=r.flags;walk.set(0xf8,r.walk_flags);c.current.target_heading=r.target_heading;c.current.target_pitch=r.target_pitch;
        }else if(event.kind==dynamic::EventKind::Commit){c.committed=c.current;++out.camera_commits;}
        else if(event.kind==dynamic::EventKind::ClearForces){c.current.force={0,0,0};c.current.radial.z=0;}
        else if(event.kind==dynamic::EventKind::SetCamera){
            view::ViewInput input{c.configuration.mode,c.current.position,camera_vector(walk.v(0xb0)),walk.f(0xbc),walk.f(0xc0),walk.f(0x104),c.view_height,c.look_height,
                presentation_flags,{0,0,0},{0,0,0},0,c.projection};
            auto v=view::select_view(input);if(!v.valid){out.boundary=v.error;return out;}
            const auto e=effects.apply(v.base_origin,v.base_direction);if(!e.supported){out.boundary="unsupported camera effects application";return out;}
            input.effected_origin=e.origin;input.effected_direction=e.direction;
            if(presentation_flags){const auto far=effects.far(v.base_origin);if(!far.supported){out.boundary="unsupported scene far-plane service";return out;}input.injected_far=far.distance;}
            out.selected_view=view::select_view(input);if(!out.selected_view.valid){out.boundary=out.selected_view.error;return out;}
        }
    }
    out.supported=true;return out;
}
}
#endif
