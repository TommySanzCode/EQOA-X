#ifndef EQOA_TERRAIN_FIT_HPP
#define EQOA_TERRAIN_FIT_HPP
#include "movement_fit.hpp"
#include "../terrain_retry/terrain_retry.hpp"
namespace eqoa_movement_fit {
// Static-terrain provider only. Ordered world traversal, actors, floor-filter
// dispatch and transformed capsules are not supplied by this mesh array.
struct TerrainProvider {
    const eqoa_sphere::Triangle* triangles;std::size_t count;
    Call init(Sphere& q,Vec3 start,Vec3 end,float radius) {
        const auto checked=eqoa_sphere::initialize(eqoa_terrain_retry::sphere(start),eqoa_terrain_retry::sphere(end),radius);
        if(!checked.valid_input||count>32767||(count&&!triangles))return {false,0};
        for(std::size_t i=0;i<count;++i)if(!eqoa_sphere::valid(triangles[i].a)||!eqoa_sphere::valid(triangles[i].b)||!eqoa_sphere::valid(triangles[i].c))return {false,0};
        return initialize(q,start,end,radius);
    }
    Call query(Sphere& q,Filter&) {
        const auto event=eqoa_terrain_retry::query_ray(q.ray,q.radius,q.inverse_radius,triangles,count);
        if(!event.query.valid_input)return {false,0};
        q.ray=event.after;
        // Source room/static results do not fill actor fields; leave them alone.
        return {true,event.query.accepted_this_call?1:0};
    }
};
struct TerrainFitResult {
    bool retry_supported=false;
    eqoa_terrain_retry::Result retry{};
    Result fit{};
    Vec3 candidate{};
};
inline TerrainFitResult retry_then_fit(const eqoa_terrain_retry::Input& body,
        State& state,const Parameters& parms,std::int32_t supplied,
        const eqoa_sphere::Triangle* triangles,std::size_t count) {
    TerrainFitResult out{};out.fit.completion=Completion::UnsupportedProvider;
    out.retry=eqoa_terrain_retry::run(body,triangles,count);
    if(!out.retry.valid)return out;
    out.retry_supported=true;
    // This candidate selection follows the initial body-query branch in Move.
    // Later retry misses still use the retained sphere center, not its endpoint.
    if(!out.retry.events[0].query.accepted_this_call) {
        out.candidate=out.retry.state.end;state.flags&=~std::uint32_t(2);
    } else {
        out.candidate=hit_point(out.retry.state);state.flags|=2;
    }
    TerrainProvider provider{triangles,count};
    out.fit=calculate(state,parms,supplied,out.candidate,provider);
    return out;
}
} // namespace eqoa_movement_fit
#endif
