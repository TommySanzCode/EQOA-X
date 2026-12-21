#ifndef EQOA_ROOM_NATIVE_WORK_HPP
#define EQOA_ROOM_NATIVE_WORK_HPP
#include "walk_process.hpp"
#include "../walk_physics/walk_physics.hpp"
#include "../walk_orientation/walk_orientation.hpp"
namespace eqoa_room_update {
namespace phys=eqoa_walk_physics;
namespace orient=eqoa_walk_orientation;
inline phys::Vec3 physics_vector(eqoa_movement_fit::Vec3 v){return {v.x,v.y,v.z};}
template<class V>inline eqoa_movement_fit::Vec3 move_vector(V v){return {v.x,v.y,v.z};}
template<class Scene>struct NativeWork {
    Scene& scene;phys::Vec3 gravity,wgravity;
    eqoa_movement_commit::Outcome last_move{};
    unsigned move_calls=0,original_move_failures=0,body_queries=0,fit_queries=0;
    Call operator()(Stage stage,Walk& w,float dt,std::int32_t supplied){
        if(stage==Stage::Physics){
            phys::Input p{};p.current={w.u(0xf8),physics_vector(w.v(0xb0)),physics_vector(w.v(0xbc)),physics_vector(w.v(0xc8)),physics_vector(w.v(0xd4)),physics_vector(w.v(0xe0)),physics_vector(w.v(0xec)),w.f(0x104),w.f(0x108)};
            p.committed={w.u(0x180),w.f(0x148),w.f(0x18c)};
            p.parameters={w.f(0x28),w.f(0x68),w.f(0x6c),w.f(0x40),w.f(0x44),w.f(0x48),w.f(0x4c)};
            p.gravity=gravity;p.wgravity=wgravity;p.gravity_enabled=w.i(0x60);p.dt=dt;
            const auto r=phys::update_physics(p);if(!r.valid)return {false,0};const auto& s=r.state;
            w.set(0xf8,s.flags);w.setv(0xb0,move_vector(s.position));w.setv(0xbc,move_vector(s.angles));w.setv(0xc8,move_vector(s.linear_velocity));
            w.setv(0xd4,move_vector(s.angular_velocity));w.setv(0xe0,move_vector(s.linear_force));w.setv(0xec,move_vector(s.angular_force));w.setf(0x104,s.vertical);w.setf(0x108,s.target_heading);
        }else if(stage==Stage::Pitch){
            const auto r=orient::auto_pitch({w.u(0xf8),w.f(0xc0),w.f(0x148),w.f(0x68),w.f(0x6c),w.f(0x70),dt});
            if(!r.valid)return {false,0};
            w.setf(0xc0,r.pitch);
        }else if(stage==Stage::Move){
            last_move=eqoa_movement_commit::move(w,supplied,scene);++move_calls;
            body_queries+=last_move.body_queries;fit_queries+=last_move.fit.query_count;
            if(last_move.completion==eqoa_movement_fit::Completion::UnsupportedProvider)return {false,0};
            if(last_move.original_return<0)++original_move_failures;
            return {true,last_move.original_return};
        }else if(stage==Stage::Directions){
            const auto r=orient::update_directions({w.f(0xbc),w.f(0xc0),w.f(0xc4)});if(!r.valid)return {false,0};
            w.setv(0x74,move_vector(r.horizontal));w.setv(0x80,move_vector(r.side));w.setv(0x8c,move_vector(r.forward));w.setv(0x98,move_vector(r.vertical));
        }else if(stage==Stage::Locomotion){
            if(!std::isfinite(dt)||dt==0)return {false,0};
            eqoa_movement_commit::locomotion(w,dt);
        }
        return {true,0};
    }
};
}
#endif
