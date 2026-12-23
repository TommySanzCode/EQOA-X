#pragma once
// Xbox HUD visibility. Only already drawn, solid world geometry can hide
// a name. This never changes a target, movement, or an interaction request.
#include "media.h"
#include "face_groups.hpp"
#include <cmath>

namespace sight {
struct Point {float x,y,z;};
inline Point point(const float *p){return {p[0],p[1],p[2]};}
inline Point sub(Point a,Point b){return {a.x-b.x,a.y-b.y,a.z-b.z};}
inline float dot(Point a,Point b){return a.x*b.x+a.y*b.y+a.z*b.z;}
inline Point cross(Point a,Point b){
    return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};
}
inline Point along(Point a,Point d,float at){return {a.x+d.x*at,a.y+d.y*at,a.z+d.z*at};}

struct Segment {
    Point origin,delta;
    float from,to;
    // Intersection is expressed as a fraction of the entire sight line.
    // Walls before the near clip plane or touching the actor do not count.
    static Segment camera(Point eye,Point end,Point forward,float near_z){
        Point d=sub(end,eye);
        float z=dot(d,forward);
        if(!(z>near_z+.04f))return {eye,d,1,0};
        return {eye,d,(near_z+.002f)/z,1-.035f/z};
    }
    bool box(const float *lo,const float *hi)const{
        float a=from,b=to;
        auto slab=[&](float p,float d,int k){
            if(fabsf(d)<.000001f)return p>=lo[k]&&p<=hi[k];
            float l=(lo[k]-p)/d,h=(hi[k]-p)/d;
            if(l>h){const float t=l;l=h;h=t;}
            if(l>a)a=l;
            if(h<b)b=h;
            return a<=b;
        };
        return a<b&&slab(origin.x,delta.x,0)&&slab(origin.y,delta.y,1)&&slab(origin.z,delta.z,2);
    }
    Segment local(const Place &p,float sine,float cosine)const{
        // Invert the translation and uniformly scaled yaw only once per
        // placement. The renderer uses a unit scale for nonpositive values.
        const float inv=1/(p.scale>0?p.scale:1);
        auto unrotate=[&](Point q){
            return Point{(cosine*q.x-sine*q.z)*inv*inv,q.y*inv,(sine*q.x+cosine*q.z)*inv*inv};
        };
        return {unrotate(sub(origin,point(p.pos))),unrotate(delta),from,to};
    }
    bool triangle(Point a,Point b,Point c,float *nearest=nullptr)const{
        const Point u=sub(b,a),v=sub(c,a),n=cross(delta,v);
        const float det=dot(u,n);
        // The visible side faces the eye. A culled back face must not
        // hide an actor's name through an otherwise open surface.
        if(det<.0000001f)return false;
        const Point s=sub(origin,a);
        const float inv=1/det,x=dot(s,n)*inv;
        if(x<-.00001f||x>1.00001f)return false;
        const Point q=cross(s,u);
        const float y=dot(delta,q)*inv;
        if(y<-.00001f||x+y>1.00001f)return false;
        const float t=dot(v,q)*inv;
        if(!(t>from&&t<to))return false;
        if(nearest&&t<*nearest)*nearest=t;
        return true;
    }
    bool solid(const Mesh *m,float *nearest=nullptr,const face_groups::Bounds *groups=nullptr)const{
        if(!m||m->skinned||from>=to)return false;
        const auto *ix=mesh_indices(m);
        for(unsigned j=0;j<m->passes;j++){
            const Surface &s=surfaces(m)[j];
            if(((s.blend||s.alpha)&&!(nearest&&s.blend==3))||s.layer||(s.lod!=0&&s.lod!=255))continue;
            if(s.first>m->indices||s.indices>m->indices-s.first)continue;
            auto near=[&](const face_groups::Bounds &b){return box(b.lo,b.hi);};
            if(face_groups::visit(s,groups,near,[&](unsigned k){
                if(ix[k]>=m->vertices||ix[k+1]>=m->vertices||ix[k+2]>=m->vertices)return false;
                auto v=[&](unsigned i){return point(packed_at(m,ix[k+i])->p);};
                return triangle(v(0),v(1),v(2),nearest)&&!nearest;
            }))return true;
        }
        return false;
    }
};
}
