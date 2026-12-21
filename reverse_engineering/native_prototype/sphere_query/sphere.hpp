#ifndef EQOA_SPHERE_QUERY_HPP
#define EQOA_SPHERE_QUERY_HPP

// Newly authored scalar reconstruction, not original source or an emulator.
// Contract: game_modules/SPHERE_QUERY.md, SUPPORT synthetic addresses below.
// Requires float32, no fast-math and no multiply/add contraction for this build.
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>

namespace eqoa_sphere {
struct Vec3 { float x,y,z; };
inline Vec3 add(Vec3 a,Vec3 b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
inline Vec3 sub(Vec3 a,Vec3 b){return {a.x-b.x,a.y-b.y,a.z-b.z};}
inline Vec3 mul(Vec3 a,float b){return {a.x*b,a.y*b,a.z*b};}
inline float dot(Vec3 a,Vec3 b){return (a.x*b.x+a.y*b.y)+a.z*b.z;}
inline Vec3 cross(Vec3 a,Vec3 b){return {a.y*b.z-a.z*b.y,-a.x*b.z+a.z*b.x,a.x*b.y-a.y*b.x};}
inline bool finite(Vec3 a){return std::isfinite(a.x)&&std::isfinite(a.y)&&std::isfinite(a.z);}
inline bool valid(Vec3 a){return finite(a)&&std::fabs(a.x)<=1000000.0f&&std::fabs(a.y)<=1000000.0f&&std::fabs(a.z)<=1000000.0f;}
inline bool normalize(Vec3& v){
    const float squared=dot(v,v);
    if(squared==0.0f)return false;
    v=mul(v,1.0f/std::sqrt(squared));return true;
}
enum class Feature { None,Face,Edge,Vertex };
inline const char* feature_name(Feature f){
    switch(f){case Feature::Face:return "face";case Feature::Edge:return "edge";case Feature::Vertex:return "vertex";default:return "none";}
}
struct Triangle {Vec3 a,b,c;std::int16_t tag;std::uint32_t ordinal,strip;};
struct Owner {std::uint32_t triangle,strip;std::int16_t tag;};
struct Result {
    bool valid_input,accepted_this_call,seeded_hit,has_hit;
    float t,distance;Vec3 center,normal;
    std::int16_t retained_tag,owner_tag;
    Feature feature;std::uint32_t triangle,strip,feature_index;
};
struct Sweep {
    Vec3 start,end,displacement,direction,normal;
    float length,inverse_length,radius,inverse_radius,best;
    std::int16_t retained_tag,owner_tag;
    bool valid_input,accepted,seeded;
    Feature feature;std::uint32_t triangle,strip,feature_index;
};
inline Sweep initialize(Vec3 s,Vec3 e,float radius,float seed_best=1.0f,std::int16_t seed_tag=-1){
    Sweep q={s,e,{0,0,0},{0,0,0},{0,0,0},0,0,radius,0,seed_best,seed_tag,-1,
             false,false,seed_best<1.0f,Feature::None,UINT32_MAX,UINT32_MAX,UINT32_MAX};
    if(!valid(s)||!valid(e)||!std::isfinite(radius)||!(radius>0.0f)||radius>1000000.0f
       ||!std::isfinite(seed_best)||seed_best<0.0f||seed_best>1.0f)return q;
    q.inverse_radius=1.0f/radius;
    // Diagnostic numerical domain excludes underflowed radius squared and infinite reciprocals.
    if(!std::isfinite(q.inverse_radius)||!(radius*radius>0.0f))return q;
    q.displacement=sub(e,s);q.direction=q.displacement;
    q.length=std::sqrt(dot(q.direction,q.direction));
    if(q.length!=0.0f){q.inverse_length=1.0f/q.length;q.direction=mul(q.direction,q.inverse_length);}
    q.valid_input=std::isfinite(q.length)&&std::isfinite(q.inverse_length)&&finite(q.direction);
    return q;
}
inline void accept(Sweep& q,float time,Vec3 normal,Feature feature,Owner owner,std::uint32_t index,bool set_tag){
    q.best=time;q.normal=normal;q.accepted=true;q.feature=feature;
    q.triangle=owner.triangle;q.strip=owner.strip;q.owner_tag=owner.tag;q.feature_index=index;
    if(set_tag)q.retained_tag=owner.tag;
}
inline Result finish(const Sweep& q){
    const Vec3 center=add(q.start,mul(q.displacement,q.best));
    const bool ok=q.valid_input&&std::isfinite(q.best)&&std::isfinite(q.best*q.length)&&finite(center)&&finite(q.normal);
    return {ok,q.accepted,q.seeded,q.seeded||q.accepted,q.best,q.best*q.length,center,q.normal,
            q.retained_tag,q.owner_tag,q.feature,q.triangle,q.strip,q.feature_index};
}

// 0x008a7d30: approaching moving sphere versus one vertex. The raw fraction is
// compared BEFORE zero clamp. Negative raw fractions may replace a seeded zero.
inline bool vertex(Sweep& q,Vec3 v,Owner owner,std::uint32_t index){
    const Vec3 w=sub(q.start,v);const float b=dot(w,q.direction);
    if(!(b<0.0f))return false;
    const float discriminant=b*b-(dot(w,w)-q.radius*q.radius);
    if(!(discriminant>0.0f))return false;
    const float ell=-(b+std::sqrt(discriminant));
    const float raw=ell*q.inverse_length;
    if(!(raw<q.best))return false;
    Vec3 normal;float time;
    if(raw>0.0f){time=raw;normal=mul(sub(add(mul(q.direction,ell),q.start),v),q.inverse_radius);}
    else {time=0.0f;normal=sub(q.start,v);normalize(normal);}
    accept(q,time,normal,Feature::Vertex,owner,index,false);return true;
}

// 0x008a77f8: edge interior, followed by first endpoint within the delta gate.
// A zero/parallel cross tests that endpoint alone. Edge time clamps BEFORE best.
inline bool edge(Sweep& q,Vec3 a,Vec3 b,Owner owner,std::uint32_t index){
    Vec3 v=sub(b,a);Vec3 k=cross(q.direction,v);
    const float squared=dot(k,k);
    if(!(squared>0.0f))return vertex(q,a,owner,index);
    const float inverse_cross_length=1.0f/std::sqrt(squared);k=mul(k,inverse_cross_length);
    const float plane_offset=-dot(k,a);
    const float delta=dot(q.start,k)+plane_offset;
    if(!(-q.radius<delta&&delta<q.radius))return false;
    const Vec3 w=sub(q.start,a);
    const float tau=-dot(cross(w,v),k)*inverse_cross_length;
    bool accepted=false;
    if(tau>0.0f&&normalize(v)){
        const Vec3 h=cross(k,v);
        const float ell=tau+std::sqrt(q.radius*q.radius-delta*delta)/dot(q.direction,h);
        const bool negative=ell<0.0f;
        const float clamped=negative?0.0f:ell;
        const float time=clamped*q.inverse_length;
        if(time<q.best){
            const Vec3 center=add(mul(q.displacement,time),q.start);
            const float projection=dot(v,center);
            if(projection-dot(a,v)>0.0f&&projection-dot(b,v)<0.0f){
                Vec3 normal=sub(center,a);normal=sub(normal,mul(v,dot(normal,v)));
                if(negative)normalize(normal);else normal=mul(normal,q.inverse_radius);
                accept(q,time,normal,Feature::Edge,owner,index,false);accepted=true;
            }
        }
    }
    if(vertex(q,a,owner,index))accepted=true;
    return accepted;
}
inline bool point_in_triangle(Vec3 p,Vec3 n,Vec3 a,Vec3 b,Vec3 c){
    if(dot(cross(sub(b,a),sub(p,b)),n)>0.0f)return false;
    if(dot(cross(sub(c,b),sub(p,c)),n)>0.0f)return false;
    return !(dot(cross(sub(a,c),sub(p,a)),n)>0.0f);
}

// 0x008a7540: original one-sided wrapper; successful faces return immediately.
inline bool triangle(Sweep& q,const Triangle& tr){
    Vec3 n=cross(sub(tr.c,tr.b),sub(tr.b,tr.a));if(!normalize(n))return false;
    if(!(dot(n,q.direction)<=0.0f))return false;
    const float offset=-dot(n,tr.a);
    const float ds=dot(q.start,n)+offset;
    if(!(ds>0.0f))return false;
    const float q1=(dot(q.end,n)+offset)-q.radius;
    const float q0=ds-q.radius;
    if(!(q1<0.0f))return false;
    const Owner owner={tr.ordinal,tr.strip,tr.tag};
    if(q0!=q1){
        const float raw=q0/(q0-q1);
        if(!(raw<q.best))return false;
        Vec3 p;float time;
        if(raw>0.0f){time=raw;p=sub(add(mul(q.displacement,raw),q.start),mul(n,q.radius));}
        else {time=0.0f;p=sub(q.start,mul(n,q.radius-q0));}
        if(point_in_triangle(p,n,tr.a,tr.b,tr.c)){
            accept(q,time,n,Feature::Face,owner,0,true);return true;
        }
    }
    bool accepted=edge(q,tr.a,tr.b,owner,0);
    if(edge(q,tr.b,tr.c,owner,1))accepted=true;
    if(edge(q,tr.c,tr.a,owner,2))accepted=true;
    return accepted;
}
inline Result query(Vec3 s,Vec3 e,float radius,const Triangle* triangles,std::size_t count,
                    float seed_best=1.0f,std::int16_t seed_tag=-1){
    Sweep q=initialize(s,e,radius,seed_best,seed_tag);
    if(count>32767||(count&&!triangles))q.valid_input=false;
    if(q.valid_input)for(std::size_t i=0;i<count;++i)
        if(!valid(triangles[i].a)||!valid(triangles[i].b)||!valid(triangles[i].c)){q.valid_input=false;break;}
    if(q.valid_input&&q.length!=0.0f)for(std::size_t i=0;i<count;++i)triangle(q,triangles[i]);
    return finish(q);
}
inline Result query_feature(Feature feature,Vec3 s,Vec3 e,float radius,Vec3 a,Vec3 b,Vec3 c,
                            float seed_best,std::int16_t seed_tag,std::int16_t primitive_tag){
    Sweep q=initialize(s,e,radius,seed_best,seed_tag);
    if(!valid(a)||(feature!=Feature::Vertex&&!valid(b))||(feature==Feature::Face&&!valid(c)))q.valid_input=false;
    if(feature==Feature::None)q.valid_input=false;
    if(q.valid_input&&q.length!=0.0f){
        const Owner owner={0,0,primitive_tag};
        if(feature==Feature::Face)triangle(q,{a,b,c,primitive_tag,0,0});
        else if(feature==Feature::Edge)edge(q,a,b,owner,0);
        else vertex(q,a,owner,0);
    }
    return finish(q);
}
} // namespace eqoa_sphere
#endif
