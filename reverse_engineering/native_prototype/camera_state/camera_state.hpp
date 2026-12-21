#ifndef EQOA_CAMERA_STATE_HPP
#define EQOA_CAMERA_STATE_HPP
// Authored finite float32 decision helper for two recovered camera routines.
// MoveCamera0x89edf0 / FindOrbitAngle0x89fc10; no time stepping, scene or physics.
#include <cmath>
#include <cstddef>
#include <cstdint>

namespace eqoa_camera {
struct Vec3 {float x,y,z;};
inline bool finite_bound(float v,float limit=1000000.0f){return std::isfinite(v)&&std::fabs(v)<=limit;}
inline bool valid_vector(Vec3 v,float limit=1000000.0f){return finite_bound(v.x,limit)&&finite_bound(v.y,limit)&&finite_bound(v.z,limit);}
inline Vec3 hpr(float heading,float pitch){
    // Original implicit output: sin(h)*cos(p), -sin(p), cos(h)*cos(p).
    const float x=std::sin(heading)*std::cos(pitch);
    const float y=-std::sin(pitch);
    const float z=std::cos(heading)*std::cos(pitch);
    return {x,y,z};
}
struct State {
    int mode;std::uint32_t flags,walk_flags;std::int32_t excluded_actor;bool direct_enabled;
    Vec3 current_anchor,committed_anchor;
    float walk_heading,walk_pitch,heading,pitch,distance,committed_pitch,committed_distance;
    float current_vertical,committed_vertical,anchor_height,default_pitch,alternate_pitch;
    float radius,near_threshold,scalar110,target_heading,target_pitch;
};
inline bool valid_state(const State& s){
    const float values[]={s.walk_heading,s.walk_pitch,s.heading,s.pitch,s.distance,s.committed_pitch,s.committed_distance,
                          s.current_vertical,s.committed_vertical,s.anchor_height,s.default_pitch,s.alternate_pitch,
                          s.radius,s.near_threshold,s.scalar110,s.target_heading,s.target_pitch};
    if(s.mode<0||s.mode>3||!valid_vector(s.current_anchor)||!valid_vector(s.committed_anchor))return false;
    for(float v:values)if(!finite_bound(v))return false;
    return s.radius>0.0f&&s.distance>=0.0f&&s.committed_distance>=0.0f&&s.near_threshold>=0.0f;
}
enum class Kind {Direct,DefaultPitch,AlternatePitch,Orbit};
inline const char* kind_name(Kind k){
    switch(k){case Kind::Direct:return "direct";case Kind::DefaultPitch:return "default_pitch";
              case Kind::AlternatePitch:return "alternate_pitch";default:return "orbit";}
}
struct Query {Kind kind;int orbit_index;Vec3 start,end;float radius,heading,pitch,distance;std::int32_t excluded_actor;};
struct Reply {int status;float best_t;};
struct Result {
    bool valid_input,callback_ok,has_position,orbit_searched,orbit_found;Vec3 position;
    std::uint32_t flags,walk_flags;float target_heading,target_pitch,orbit_angle;unsigned query_count;
};
inline Query current_query(const State& s,float h,float p,bool subtract,Kind kind){
    const Vec3 direction=hpr(h,p);Query q={kind,-1,s.current_anchor,s.current_anchor,s.radius,h,p,s.distance,s.excluded_actor};
    q.start.y=s.current_anchor.y+s.anchor_height;
    if(subtract){
        q.end.x=s.current_anchor.x-direction.x*s.distance;
        q.end.y=(s.current_anchor.y+s.anchor_height)-direction.y*s.distance;
        q.end.z=s.current_anchor.z-direction.z*s.distance;
    } else {
        q.end.x=s.current_anchor.x+direction.x*s.distance;
        q.end.y=(s.current_anchor.y+s.anchor_height)+direction.y*s.distance;
        q.end.z=s.current_anchor.z+direction.z*s.distance;
    }
    q.start.y=q.start.y+s.current_vertical;q.end.y=q.end.y+s.current_vertical;return q;
}
inline Query orbit_query(const State& s,float heading,int index){
    const Vec3 direction=hpr(heading,-s.committed_pitch);
    Query q={Kind::Orbit,index,s.committed_anchor,s.committed_anchor,s.radius,heading,-s.committed_pitch,s.committed_distance,s.excluded_actor};
    q.start.y=s.committed_anchor.y+s.anchor_height;
    q.end.x=s.committed_anchor.x+direction.x*s.committed_distance;
    q.end.y=(s.committed_anchor.y+s.anchor_height)+direction.y*s.committed_distance;
    q.end.z=s.committed_anchor.z+direction.z*s.committed_distance;
    q.start.y=q.start.y+s.committed_vertical;q.end.y=q.end.y+s.committed_vertical;return q;
}
template<class Callback> inline bool call(Callback& callback,const Query& query,Reply& reply,Result& out){
    ++out.query_count;
    if(!valid_vector(query.start,4000000.0f)||!valid_vector(query.end,4000000.0f)
       ||!callback(query,reply)||reply.status<-1||reply.status>1
       ||!std::isfinite(reply.best_t)||reply.best_t<0.0f||reply.best_t>1.0f){out.callback_ok=false;return false;}
    return true;
}
inline Result initial_result(const State& s){
    return {valid_state(s),true,false,false,false,{0,0,0},s.flags,s.walk_flags,s.target_heading,s.target_pitch,s.heading,0};
}
template<class Callback> inline bool find_orbit(const State& s,Callback& callback,Result& out){
    const float quarter=0.7853982f,half=1.5707964f,three_quarter=2.3561945f,pi=3.1415927f,tau=6.2831855f;
    const float angles[]={s.heading,std::fmod(s.heading+quarter,tau),std::fmod(s.heading-quarter,tau),
                          std::fmod(s.heading+half,tau),std::fmod(s.heading-half,tau),
                          std::fmod(s.heading+three_quarter,tau),std::fmod(s.heading-three_quarter,tau),
                          std::fmod(s.heading+pi,tau)};
    out.orbit_angle=angles[0];out.target_heading=angles[0];out.orbit_searched=true;out.orbit_found=false;
    for(int i=0;i<8;++i){
        Reply reply{};if(!call(callback,orbit_query(s,angles[i],i),reply,out))return false;
        if(reply.status==0){out.orbit_angle=angles[i];out.target_heading=angles[i];out.orbit_found=true;return true;}
    }
    return true;
}
template<class Callback> inline Result decide_orbit(const State& s,Callback& callback){
    Result out=initial_result(s);if(out.valid_input)find_orbit(s,callback,out);return out;
}
inline void final_current_position(const State& s,Result& out){
    out.position=current_query(s,s.heading,-s.pitch,false,Kind::Direct).end;
    out.has_position=valid_vector(out.position,4000000.0f);
    if(!out.has_position)out.valid_input=false;
}
template<class Callback> inline Result decide_move(const State& s,Callback& callback){
    Result out=initial_result(s);if(!out.valid_input)return out;
    if(s.mode!=3){
        const bool behind=s.mode==2;
        const Query q=current_query(s,behind?s.walk_heading:s.heading,behind?s.walk_pitch:-s.pitch,behind,Kind::Direct);
        out.position=q.end;
        if(s.direct_enabled){
            Reply reply{};if(!call(callback,q,reply,out))return out;
            // Original scene status is ignored: inherited GetHitPoint uses current best_t.
            out.position={q.start.x+(q.end.x-q.start.x)*reply.best_t,
                          q.start.y+(q.end.y-q.start.y)*reply.best_t,
                          q.start.z+(q.end.z-q.start.z)*reply.best_t};
        }
        out.has_position=valid_vector(out.position,4000000.0f);
        if(!out.has_position)out.valid_input=false;
        return out;
    }
    if((s.flags&0xdu)!=0){final_current_position(s,out);return out;}
    Reply reply{};
    if(!call(callback,current_query(s,s.heading,-s.default_pitch,false,Kind::DefaultPitch),reply,out))return out;
    if(reply.status==0){
        if(s.pitch!=s.default_pitch){out.target_pitch=s.default_pitch;out.flags|=8u;}
    } else if(s.near_threshold<s.distance){out.flags|=4u;}
    else {
        if(!call(callback,current_query(s,s.heading,-s.alternate_pitch,false,Kind::AlternatePitch),reply,out))return out;
        if(reply.status==0&&s.scalar110<0.9f){
            if(s.pitch!=s.alternate_pitch){out.target_pitch=s.alternate_pitch;out.flags|=8u;}
        } else {
            if(!find_orbit(s,callback,out))return out;
            if(!out.orbit_found)out.flags|=2u;
            else if(s.heading!=out.target_heading){out.flags|=1u;out.walk_flags|=0x200u;}
        }
    }
    final_current_position(s,out);return out;
}
} // namespace eqoa_camera
#endif
