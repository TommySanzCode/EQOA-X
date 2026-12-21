#ifndef EQOA_MOVEMENT_COMMIT_STATIC_SCENE_HPP
#define EQOA_MOVEMENT_COMMIT_STATIC_SCENE_HPP
#include "movement_commit.hpp"
#include "../movement_fit/terrain_fit.hpp"
namespace eqoa_movement_commit {
// Caller explicitly supplies environment collision and point classification.
// No missing environment is silently replaced by a dry/empty world here.
// This adapter remains static triangles only; actor/filter dispatch is absent.
template<class Environment>struct StaticScene {
    TerrainProvider terrain;Environment& environment;
    Call init(Sphere& q,Vec3 a,Vec3 b,float radius,Stage){return terrain.init(q,a,b,radius);}
    Call query(Sphere& q,Filter& f,Stage){return terrain.query(q,f);}
    Call redirect(Sphere& q,Vec3 bias){
        const auto result=eqoa_collision_skitter::skitter({q.ray,bias});
        if(!result.valid)return {false,0};
        q.ray=result.state;return {true,result.skittered?1:0};
    }
    Call normalize(Vec3& v){
        // The guard belongs to this bounded adapter, not original Normalize.
        if(!eqoa_collision_skitter::bounded(v))return {false,0};
        const auto n=eqoa_collision_skitter::normalize(v);
        if(!eqoa_collision_skitter::finite(v)||!eqoa_collision_skitter::finite(n))return {false,0};
        return {true,n.normalized?1:0};
    }
    Call env_init(EnvRay& q,Vec3 a,Vec3 b,std::uint32_t mask){return environment.init(q,a,b,mask);}
    Call env_query(EnvRay& q){return environment.query(q);}
    EnvFlags env_flags(Vec3 p){return environment.flags(p);}
};
}
#endif
