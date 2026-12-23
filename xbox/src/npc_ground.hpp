#pragma once
#include "../sphere_query/sphere.hpp"

// Presentation only. ExtrapolateGround (00cbce40) uses this vertical
// 10 cm sphere, separately from the local walker's physics.
namespace npc_ground {
using V=eqoa_sphere::Vec3;
using Sweep=eqoa_sphere::Sweep;
using Face=eqoa_sphere::Triangle;
constexpr float radius=.1f,reach=1.5f;
struct Contact {
    Face face;
    V normal,origin,last;
    float height;
    bool valid,prop;
};
inline Sweep probe(V p){
    return eqoa_sphere::initialize({p.x,p.y+reach,p.z},{p.x,p.y-reach,p.z},radius);
}
inline bool admissible(const Sweep &s,float y,bool prop){
    // Never catch on a steep side wall, or climb a counter above a
    // creature walking past. Trust the server for unsupported locations.
    if(!(s.normal.y>=.5f&&s.best>0.f&&s.best<1.f))return false;
    const float delta=(s.start.y-3.f*s.best-radius)-y;
    return fabsf(delta)<=(prop?.38f:reach);
}
inline bool reuse(Contact &hit,V p){
    if(!hit.valid)return false;
    V d=eqoa_sphere::sub(p,hit.origin);
    if(p.x==hit.last.x&&p.z==hit.last.z&&p.y==hit.last.y)return true;
    // Keep a single owned triangle for short steps on a continuous
    // surface. A boundary, new storey or placed object needs a full probe.
    if(hit.prop||d.x*d.x+d.z*d.z>.64f||fabsf(d.y)>.65f)return false;
    auto s=probe(p);
    if(!eqoa_sphere::triangle(s,hit.face)||s.feature!=eqoa_sphere::Feature::Face||
       !admissible(s,p.y,false))return false;
    hit.last=p;hit.normal=s.normal;
    hit.height=eqoa_sphere::finish(s).center.y-radius;
    return true;
}
bool support(Contact &hit,V p);
inline void tilt(const Contact &hit,int type,float yaw,float death,float &pitch,float &roll){
    pitch=roll=0.f;
    if(hit.prop||(!death&&type!=2&&type!=3)||hit.normal.y>=1.f)return;
    const V n=hit.normal;
    V right=eqoa_sphere::cross(n,{sinf(yaw),0,cosf(yaw)});
    if(!eqoa_sphere::normalize(right))return;
    const auto f=eqoa_sphere::cross(right,n);
    pitch=-atan2f(f.y,sqrtf(fmaxf(0.f,1-f.y*f.y)))*((type==2||type==3)?1.f:death);
    if(type==3||death>0.f)
        roll=atan2f(right.y,sqrtf(fmaxf(0.f,1-right.y*right.y)))*(type==3?1.f:death);
}
struct Track {
    Contact floor;
    unsigned death_tick;
    bool moved,dead;
    void update(bool moving,bool dying,unsigned now){
        if(moving)moved=true;
        if(dying&&!dead)death_tick=now;
        dead=dying;
    }
    float death(unsigned now)const{return dead?fminf((now-death_tick)*.001f,1.f):0.f;}
};
inline bool allowed(unsigned kind,unsigned role,unsigned state,unsigned flags){
    // TYPE_CREATURE, NPC or pet. Exclude players, jumps, underwater
    // updates and swimmers, including bodies that idle in the water.
    return kind==130&&role<2&&!(flags&4)&&(state<=5||state==10||state==11||state==14);
}
}
