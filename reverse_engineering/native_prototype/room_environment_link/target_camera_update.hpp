#ifndef EQOA_REU_CAMERA_UPDATE_HPP
#define EQOA_REU_CAMERA_UPDATE_HPP
#include "../room_update/native_work.hpp"
#include "../camera_dynamics/camera_physics.hpp"
#include "target_timing_plan.hpp"
#include "../camera_state/camera_state.hpp"
#include "../camera_view/camera_view.hpp"
#include "../sphere_query/sphere.hpp"
namespace eqoa_room_update {
namespace camera=eqoa_camera;
namespace dynamic=eqoa_camera_dynamics;
namespace view=eqoa_camera_view;
struct CameraBlock {
    std::int64_t time;std::uint32_t flags;
    camera::Vec3 angles,velocity,force,radial,position;float target_heading,target_pitch;
};
static_assert(sizeof(CameraBlock)==80&&offsetof(CameraBlock,position)==60,"authored camera projection");
struct Camera {
    CameraBlock current{},committed{};
    camera::State configuration{};
    dynamic::Parameters physics{};
    float view_height=0,look_height=0;
    view::Projection projection{};
};
struct EffectResult {bool supported;camera::Vec3 origin,direction;};
struct FarResult {bool supported;float distance;};
struct FrameResult {
    bool supported=false;const char* boundary=nullptr;ProcessResult walk{};
    unsigned camera_steps=0,camera_moves=0,camera_commits=0,camera_queries=0;
    view::PrepassResult heading{};view::ViewResult selected_view{};
};
template<class V>inline camera::Vec3 camera_vector(V v){return {v.x,v.y,v.z};}
inline dynamic::State physics_state(const CameraBlock& b,std::uint32_t flags){
    return {b.flags,flags,b.angles.x,b.angles.y,b.angles.z,b.velocity.x,b.velocity.y,b.velocity.z,
        b.force.x,b.force.y,b.force.z,b.radial.x,b.radial.y,b.radial.z,b.target_heading,b.target_pitch};
}
inline void write_physics(CameraBlock& b,Walk& walk,const dynamic::State& s){
    b.flags=s.flags;walk.set(0xf8,s.walk_flags);b.angles={s.heading,s.pitch,s.third_angle};
    b.velocity={s.velocity_h,s.velocity_p,s.velocity_r};b.force={s.force_h,s.force_p,s.force_r};
    b.radial={s.distance,s.velocity_d,s.force_d};b.target_heading=s.target_heading;b.target_pitch=s.target_pitch;
}
inline camera::State project(const Camera& c,const Walk& walk){
    auto s=c.configuration;const auto& b=c.current;s.flags=b.flags;s.walk_flags=walk.u(0xf8);s.excluded_actor=walk.i(0x64);
    s.current_anchor=camera_vector(walk.v(0xb0));s.committed_anchor=camera_vector(walk.v(0x138));
    s.walk_heading=walk.f(0xbc);s.walk_pitch=walk.f(0xc0);s.current_vertical=walk.f(0x104);s.committed_vertical=walk.f(0x18c);s.scalar110=walk.f(0x110);
    s.heading=b.angles.x;s.pitch=b.angles.y;s.distance=b.radial.x;s.committed_pitch=c.committed.angles.y;s.committed_distance=c.committed.radial.x;
    s.near_threshold=c.physics.intermediate;s.target_heading=b.target_heading;s.target_pitch=b.target_pitch;return s;
}
struct StaticCameraQuery {
    const eqoa_sphere::Triangle* triangles;std::size_t count;unsigned calls=0,hits=0;
    bool operator()(const camera::Query& q,camera::Reply& reply){
        const auto r=eqoa_sphere::query({q.start.x,q.start.y,q.start.z},{q.end.x,q.end.y,q.end.z},q.radius,triangles,count);
        ++calls;if(r.accepted_this_call)++hits;reply={r.accepted_this_call?1:0,r.t};return r.valid_input;
    }
};
// The caller supplies effects update/application and optional scene far-plane
// service. Identity effects in tests are authored fixtures, not recovered effects.
// Each outer camera call finishes ALL inherited walk work before camera work.
template<class Work,class WalkObserver,class Queries,class Effects,class Observer>
FrameResult update(Walk& walk,Camera& c,std::int64_t walk_scene_time,std::int64_t camera_scene_time,
        std::int32_t presentation_flags,Work& work,WalkObserver& walk_observer,Queries& queries,Effects& effects,Observer& observe){
    FrameResult out{};out.walk=process(walk,walk_scene_time,0,work,walk_observer);
    if(!out.walk.supported){out.boundary=out.walk.boundary;return out;}
    out.heading=view::prepass({c.configuration.mode,c.current.position,camera_vector(walk.v(0xb0)),c.current.angles.x});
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
struct IgnoreCameraEvents {void operator()(const dynamic::Event&,const Camera&,const Walk&)const{}};
}
#endif
