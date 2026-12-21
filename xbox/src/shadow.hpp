#pragma once
// VIScene::RenderShadow, 0087ee00. Worker geometry is in the same world
// coordinates as the room vertices and the actor's bone transforms.
#include "media.h"
#include <cmath>
namespace shadow {
constexpr unsigned slots[]={5,6,4,7,0,1},max_queue=128,max_triangles=200;
struct Point {
    float x,y,z;
    float axis(unsigned k)const{return k==0?x:k==1?y:z;}
};
inline Point point(const float *p){return {p[0],p[1],p[2]};}
inline Point sub(Point a,Point b){return {a.x-b.x,a.y-b.y,a.z-b.z};}
inline Point mul(Point a,float b){return {a.x*b,a.y*b,a.z*b};}
inline Point add(Point a,Point b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
inline float dot(Point a,Point b){return a.x*b.x+a.y*b.y+a.z*b.z;}
inline Point cross(Point u,Point v){
    return {u.y*v.z-u.z*v.y,u.z*v.x-u.x*v.z,u.x*v.y-u.y*v.x};
}
struct Box {
    Point lo,hi;
    void include(Point p){
        if(p.x<lo.x)lo.x=p.x;if(p.x>hi.x)hi.x=p.x;
        if(p.y<lo.y)lo.y=p.y;if(p.y>hi.y)hi.y=p.y;
        if(p.z<lo.z)lo.z=p.z;if(p.z>hi.z)hi.z=p.z;
    }
    bool touches(const float *a,const float *b)const{
        return lo.x<=b[0]&&hi.x>=a[0]&&lo.z<=b[2]&&hi.z>=a[2]&&lo.y<=b[1]&&hi.y>=a[1];
    }
    // VIClipper visits -X,+X,-Y,+Y,-Z,+Z. Keep vertices on each
    // plane once. Nine vertices suffice for a triangle cut by six planes.
    unsigned clip(Point *p)const{
        Point scratch[10];unsigned n=3;
        Point *src=p,*dst=scratch;
        for(unsigned k=0;k<6;k++){
            const unsigned axis=k>>1;
            const float edge=(k&1?hi:lo).axis(axis);
            const float sign=k&1?1.f:-1.f;
            Point last=src[n-1];
            float d=(last.axis(axis)-edge)*sign;
            unsigned len=0;
            for(unsigned j=0;j<n;j++){
                Point next=src[j];
                const float e=(next.axis(axis)-edge)*sign;
                if((d>0&&e<0)||(d<0&&e>0)){
                    if(len>=9)return 0;
                    dst[len++]=add(last,mul(sub(next,last),d/(d-e)));
                }
                if(e<=0){if(len>=9)return 0;dst[len++]=next;}
                last=next;d=e;
            }
            if(len<3)return 0;
            n=len;Point *old=src;src=dst;dst=old;
        }
        return n;
    }
};
struct Footprint {
    Point origin,inv_x,inv_z,translation;
    Box local,query;
    float du,dv;
    // Perform the pivot and row operations of VIMatrix44::Invert (0080c788).
    // A rigid inverse loses different low bits near large world coordinates.
    static bool inverse(const float *m,float a[4][8]){
        for(unsigned i=0;i<4;i++)for(unsigned k=0;k<4;k++){
            a[i][k]=m[4*i+k];a[i][4+k]=i==k?1.f:0.f;
        }
        for(unsigned i=0;i<4;i++){
            unsigned pivot=i;
            for(unsigned j=i+1;j<4;j++)
                if(fabsf(a[j][i])>fabsf(a[pivot][i]))pivot=j;
            if(!a[pivot][i])return false;
            const float r=1.f/a[pivot][i];
            for(unsigned k=0;k<8;k++){
                float t=a[pivot][k];a[pivot][k]=a[i][k];a[i][k]=t*r;
            }
            for(unsigned j=0;j<4;j++)if(j!=i){
                const float v=-a[j][i];
                for(unsigned k=0;k<8;k++)a[j][k]+=v*a[i][k];
            }
        }
        return true;
    }
    // A missing slot supplies the actor transform.
    bool init(const float *m,const Point *nodes){
        const Point x=point(m),y=point(m+4),z=point(m+8);
        origin=point(m+12);
        float a[4][8];
        if(!inverse(m,a))return false;
        inv_x={a[0][4],a[1][4],a[2][4]};
        const Point inv_y={a[0][5],a[1][5],a[2][5]};
        inv_z={a[0][6],a[1][6],a[2][6]};
        translation=point(a[3]+4);
        for(unsigned i=0;i<6;i++){
            Point p=nodes[i];
            Point q=add({dot(inv_x,p),dot(inv_y,p),dot(inv_z,p)},translation);
            if(i>=4)q=mul(q,.5f);
            if(!i)local={q,q};else local.include(q);
        }
        local.lo.x-=.2f;local.lo.z-=.2f;local.hi.x+=.2f;local.hi.z+=.2f;
        for(unsigned i=0;i<8;i++){
            Point p=add(add(mul(x,i&1?local.hi.x:local.lo.x),
                            mul(y,i&2?local.hi.y:local.lo.y)),
                        mul(z,i&4?local.hi.z:local.lo.z));
            p=add(p,origin);
            if(!i)query={p,p};else query.include(p);
        }
        query.lo.y=origin.y-1;query.hi.y=origin.y+.5f;
        du=1.f/(local.hi.x-local.lo.x);
        dv=1.f/(local.hi.z-local.lo.z);
        return true;
    }
    ShadowVertex vertex(Point a)const{
        a.y+=.04f;
        const float d=origin.y-a.y;
        const float falloff=d<=0?1:d>=1?0:1-d;
        return {{a.x,a.y,a.z},{(dot(a,inv_x)+translation.x-local.lo.x)*du,
                               (dot(a,inv_z)+translation.z-local.lo.z)*dv},
                falloff*.65f};
    }
    // Order here is VI collision order. The stored Xbox draw list reverses
    // vertices 1 and 2. VIPlane takes (C-B) cross (B-A).
    unsigned project(Point a,Point b,Point c,ShadowTriangle *out,unsigned limit)const{
        const Point normal=cross(sub(c,b),sub(b,a));
        // Reset multiplies 80 by float 0x3c8efa35 before calling cosf.
        constexpr float cos80=.17364822328090668f;
        if(!(normal.y>0)||normal.y*(1.f/sqrtf(dot(normal,normal)))<cos80)return 0;
        Point p[10]={a,b,c};
        unsigned n=query.clip(p);
        if(!n)return 0;
        if(n-2>limit)n=limit+2;
        ShadowVertex first=vertex(p[0]),prev=vertex(p[1]);
        for(unsigned j=2;j<n;j++){
            const ShadowVertex next=vertex(p[j]);
            out[j-2]={{first,prev,next}};prev=next;
        }
        return n-2;
    }
};
inline bool within(Point pos,Point eye){
    const Point q=sub(pos,eye);
    return dot(q,q)<2500.f;
}
unsigned receive(const Footprint &box,ShadowTriangle *triangles);
}
