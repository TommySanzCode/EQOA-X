#pragma once
#include "eqoa_skin.h"
#include "media.h"
#include <cmath>
// Bind-space boxes for every bone influencing the actual stored vertices.
// Positive weights summing to 127 put a vertex in the convex hull of its
// transformed boxes. Unknown weight layouts fail open and use normal drawing.
namespace pose_bounds {
struct Box {
    float lo[3],hi[3];bool valid;
    void include(const float *v){
        for(int k=0;k<3;k++){
            if(!valid||lo[k]>v[k])lo[k]=v[k];
            if(!valid||hi[k]<v[k])hi[k]=v[k];
        }
        valid=true;
    }
    void merge(const Box &b,const float *m){
        if(!b.valid)return;
        for(int k=0;k<3;k++){
            float a=m[12+k],z=a;
            for(int j=0;j<3;j++){
                float t=m[j*4+k];
                a+=t*(t>=0?b.lo[j]:b.hi[j]);z+=t*(t>=0?b.hi[j]:b.lo[j]);
            }
            if(!valid||a<lo[k])lo[k]=a;
            if(!valid||z>hi[k])hi[k]=z;
        }
        valid=true;
    }
};
struct Bind {
    const ActorInfo *actor;
    unsigned bones;
    bool ready;
    Box boxes[EQOA_BONES];
    void init(const ActorInfo *info,const Mesh *m,unsigned count){
        actor=info;bones=count;ready=false;
        if(!count||count>EQOA_BONES)return;
        for(unsigned i=0;i<count;i++)boxes[i].valid=false;
        for(unsigned i=0;i<m->vertices;i++){
            const auto *p=packed_at(m,i);
            const auto *bone=(const uint8_t*)(p+1),*weight=bone+4;
            unsigned sum=0;
            for(unsigned j=0;j<4;j++){
                if(!weight[j])continue;
                if(bone[j]>=count)return;
                boxes[bone[j]].include(p->p);sum+=weight[j];
            }
            if(sum!=127)return;
        }
        ready=true;
    }
    Box posed(const EqoaSkinNode *pose)const{
        Box out{};
        for(unsigned i=0;i<bones;i++)out.merge(boxes[i],&pose[i].blend.m[0][0]);
        return out;
    }
};
inline bool bounds(Box &box,const ActorInfo *info,const Draw &d,const float *basis=nullptr){
    Box local{};
    if(d.pose&&d.mesh->skinned){
        // Different characters can map to the same bucket for an
        // entire encounter. Retain a few alternatives before replacing
        // a bind box. No mesh pointer survives a media cache wrap.
        constexpr unsigned ways=4,sets=8;
        static Bind pool[sets][ways];
        static uint8_t next[sets];
        const unsigned set=(info->id*2654435761u)>>29;
        unsigned slot=0;
        while(slot<ways&&(pool[set][slot].actor!=info||
                           pool[set][slot].bones!=unsigned(d.bones)))++slot;
        if(slot==ways){
            slot=next[set];
            next[set]=(slot+1)%ways;
            pool[set][slot].init(info,d.mesh,d.bones);
        }
        Bind &b=pool[set][slot];
        if(!b.ready)return false;
        local=b.posed(static_cast<const EqoaSkinNode*>(d.pose));
    }else{
        local.include(info->low);local.include(info->high);
    }
    if(!local.valid)return false;
    if(d.mount){Box attached{};attached.merge(local,d.mount);local=attached;}
    if(basis)box.merge(local,basis);
    else{
        const Place &p=*d.place;
        float sc=p.scale>0?p.scale:1,co=cosf(p.yaw)*sc,si=sinf(p.yaw)*sc;
        float a=sinf(d.pitch),b=cosf(d.pitch);
        const float m[]={co,0,-si,0, a*si,b*sc,a*co,0, b*si,-a*sc,b*co,0,p.pos[0],p.pos[1],p.pos[2],1};
        box.merge(local,m);
    }
    const float pad=.035f+d.inflate*4;
    for(int k=0;k<3;k++){
        box.lo[k]-=pad;box.hi[k]+=pad;
        if(!(box.lo[k]<=box.hi[k]))return false;
    }
    return box.valid;
}
}
