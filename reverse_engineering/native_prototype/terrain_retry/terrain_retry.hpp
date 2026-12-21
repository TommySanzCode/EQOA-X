#ifndef EQOA_TERRAIN_RETRY_HPP
#define EQOA_TERRAIN_RETRY_HPP
// Static terrain diagnostic composition only. The two existing algorithms are
// immutable relative includes; this does not implement Move or scene traversal.
#include "../sphere_query/sphere.hpp"
#include "../collision_skitter/collision_skitter.hpp"
#include <cstddef>
#include <cstdint>
namespace eqoa_terrain_retry {
using Vec3=eqoa_collision_skitter::Vec3;
using Ray=eqoa_collision_skitter::Ray;
using Triangle=eqoa_sphere::Triangle;
struct Input {Vec3 start,end,bias;float radius;std::uint32_t retry_budget;};
enum class Kind : std::uint32_t {Query=1,Skitter=2};
enum class Stop : std::uint32_t {None=0,NoNewAcceptance=1,RetryBudgetExhausted=2,InputError=3,InitializationError=4,QueryError=5,SkitterError=6};
inline const char* stop_name(Stop s){switch(s){
    case Stop::NoNewAcceptance:return "no_new_acceptance";
    case Stop::RetryBudgetExhausted:return "retry_budget_exhausted";
    case Stop::InputError:return "input_error";
    case Stop::InitializationError:return "initialization_error";
    case Stop::QueryError:return "query_error";
    case Stop::SkitterError:return "skitter_error";
    default:return "none";}}
struct Event {
    Kind kind;Ray before,after;
    eqoa_sphere::Result query;
    eqoa_collision_skitter::Result redirect;
    std::uint32_t tested_triangles;
};
struct Result {
    bool valid;const char* error;bool started;
    Ray initial_state,state;
    float radius,inverse_radius;
    std::uint32_t query_count,skitter_count,event_count;
    Stop stop;Event events[5];
};
inline eqoa_sphere::Vec3 sphere(Vec3 v){return {v.x,v.y,v.z};}
inline Vec3 ray_vec(eqoa_sphere::Vec3 v){return {v.x,v.y,v.z};}
inline bool query_domain(const Ray& r){
    return eqoa_sphere::valid(sphere(r.start))&&eqoa_sphere::valid(sphere(r.end))
        &&eqoa_collision_skitter::finite(r)&&r.length>=0.0f&&r.inverse_length>=0.0f
        &&r.hit_time>=0.0f&&r.hit_time<=1.0f&&r.tag>=-32768&&r.tag<=32767;
}
inline Event query_ray(const Ray& r,float radius,float inverse_radius,const Triangle* triangles,std::size_t count){
    Event event{};event.kind=Kind::Query;event.before=event.after=r;
    const bool ok=query_domain(r);
    // Do not invoke sphere::initialize/query here: retained normal/time/tag and
    // all supplied ray caches must survive an ordinary failed Skitter call.
    eqoa_sphere::Sweep sweep={sphere(r.start),sphere(r.end),sphere(r.delta),sphere(r.current_direction),sphere(r.normal),
        r.length,r.inverse_length,radius,inverse_radius,r.hit_time,
        ok?static_cast<std::int16_t>(r.tag):std::int16_t(-1),-1,ok,false,r.hit_time<1.0f,
        eqoa_sphere::Feature::None,UINT32_MAX,UINT32_MAX,UINT32_MAX};
    if(ok&&sweep.length!=0.0f){
        for(std::size_t i=0;i<count;++i)eqoa_sphere::triangle(sweep,triangles[i]);
        event.tested_triangles=static_cast<std::uint32_t>(count);
    }
    event.query=eqoa_sphere::finish(sweep);
    // This finite host adapter commits a query result only when valid. Source
    // code has no equivalent rejection/rollback contract for nonfinite math.
    if(event.query.valid_input){
        event.after.hit_time=sweep.best;event.after.tag=sweep.retained_tag;event.after.normal=ray_vec(sweep.normal);
    }
    return event;
}
inline Result run(const Input& in,const Triangle* triangles,std::size_t count){
    Result r{};r.stop=Stop::InputError;
    if(!eqoa_collision_skitter::bounded(in.start)||!eqoa_collision_skitter::bounded(in.end)
        ||!eqoa_collision_skitter::bounded(in.bias)||in.retry_budget>2){r.error="invalid_retry_input";return r;}
    if(count>32767||(count&&!triangles)){r.error="invalid_geometry";return r;}
    for(std::size_t i=0;i<count;++i)if(!eqoa_sphere::valid(triangles[i].a)||!eqoa_sphere::valid(triangles[i].b)||!eqoa_sphere::valid(triangles[i].c)){
        r.error="invalid_geometry";return r;}
    if(!std::isfinite(in.radius)||!(in.radius>0.0f)||in.radius>1000000.0f){r.error="invalid_radius";return r;}
    r.radius=in.radius;r.inverse_radius=1.0f/in.radius;
    if(!std::isfinite(r.inverse_radius)||!(in.radius*in.radius>0.0f)){r.error="invalid_radius";return r;}
    const auto initial=eqoa_collision_skitter::initialize(in.start,in.end);
    if(!initial.valid){r.error="invalid_initial_ray";r.stop=Stop::InitializationError;return r;}
    r.initial_state=r.state=initial.state;r.started=true;
    for(;;){
        Event& q=r.events[r.event_count++];q=query_ray(r.state,r.radius,r.inverse_radius,triangles,count);++r.query_count;
        if(!q.query.valid_input){r.error="invalid_query_output";r.stop=Stop::QueryError;return r;}
        r.state=q.after;
        if(!q.query.accepted_this_call){r.valid=true;r.stop=Stop::NoNewAcceptance;return r;}
        if(r.skitter_count>=in.retry_budget){r.valid=true;r.stop=Stop::RetryBudgetExhausted;return r;}
        Event& s=r.events[r.event_count++];s.kind=Kind::Skitter;s.before=s.after=r.state;
        s.redirect=eqoa_collision_skitter::skitter({r.state,in.bias});++r.skitter_count;
        if(!s.redirect.valid){r.error="invalid_skitter_step";r.stop=Stop::SkitterError;return r;}
        s.after=s.redirect.state;r.state=s.after;
        // Ordinary skittered=false does not suppress the next terrain query.
    }
}
} // namespace eqoa_terrain_retry
#endif
