#pragma once
#include "media.h"
#include <string.h>

// Consecutive passes that use the same mapping can share a transformed
// vertex range. The actor file is immutable while the client is running.
// Keep offsets, never pointers into the wrapping mesh cache. The lookup
// depends on LOD but not dye, outfit texture, bone pose, location or time.
enum { ACTOR_PASSES=64,ACTOR_LAYOUTS=128,ACTOR_RUNS=68 };
typedef struct {uint16_t lo,hi;} ActorRun;
// Both group (first pass) and run (first occupied interval) are one-based.
// A zero run uses the whole span, including on cache capacity fallback.
typedef struct {uint16_t lo,hi;uint8_t group,run;} ActorSpan;
typedef struct {
    unsigned valid,offset,lod,vertices,passes,indices;
    ActorSpan span[ACTOR_PASSES];
    ActorRun runs[ACTOR_RUNS];
} ActorLayout;
enum { ACTOR_WAYS=4, ACTOR_SETS=ACTOR_LAYOUTS/ACTOR_WAYS };
static ActorLayout layouts[ACTOR_SETS][ACTOR_WAYS];
static uint8_t layout_next[ACTOR_SETS];
static ActorLayout *actor_layout(const Draw *d){
    // Query by geometry and LOD, even for the second lookup that
    // resolves an occupied vertex run. Rotate only on a real miss.
    unsigned set=(((d->geometry_offset*2654435761u)>>27)^d->lod)&(ACTOR_SETS-1u);
    for(unsigned j=0;j<ACTOR_WAYS;j++){
        ActorLayout *a=&layouts[set][j];
        if(a->valid&&a->offset==d->geometry_offset&&a->lod==d->lod)return a;
    }
    unsigned slot=layout_next[set];
    layout_next[set]=(slot+1)%ACTOR_WAYS;
    return &layouts[set][slot];
}
// Packed LODs can share isolated vertices with another LOD. Preserve the
// original indices while avoiding all skinning and lighting in the holes.
// Finish a group before recording a different UV mapping over its marks.
static unsigned actor_runs(ActorLayout *a,unsigned group,const uint8_t *marks,unsigned first){
    if(!group)return first;
    ActorSpan *span=a->span+group-1;
    unsigned next=first,i=span->lo;
    while(i<span->hi){
        unsigned lo=i++;
        while(i<span->hi&&marks[i]==group)i++;
        if(lo==span->lo&&i==span->hi)return first;
        if(next==ACTOR_RUNS)return first;
        a->runs[next++]=(ActorRun){lo,i};
        while(i<span->hi&&marks[i]!=group)i++;
    }
    span->run=first+1;
    return next;
}
static const ActorSpan *actor_spans(const Draw *d){
    const Mesh *m=d->mesh;
    if(d->kind!=MEDIA_ACTOR||!m->passes||m->passes>ACTOR_PASSES||
       !m->vertices||m->vertices>65535)return NULL;
    ActorLayout *a=actor_layout(d);
    if(a->valid&&a->offset==d->geometry_offset&&a->lod==d->lod&&
       a->vertices==m->vertices&&a->passes==m->passes&&a->indices==m->indices)return a->span;
    a->valid=0;
    const Surface *s=surfaces(m);
    const uint16_t *indices=mesh_indices(m);
    static uint8_t marks[POSE_CACHE];
    int track=m->vertices<=sizeof marks;
    if(track)memset(marks,0,m->vertices);
    unsigned group=0,next=0;
    for(unsigned i=0;i<m->passes;i++){
        const Surface *p=s+i;
        a->span[i]=(ActorSpan){0};
        if(!p->indices||(p->lod!=255&&p->lod!=d->lod))continue;
        if(p->indices%3||p->first>m->indices||p->indices>m->indices-p->first)return NULL;
        if(!group||memcmp(s[group-1].uv,p->uv,24)||memcmp(s[group-1].scroll,p->scroll,8)){
            if(track)next=actor_runs(a,group,marks,next);
            group=i+1;
            a->span[i].lo=65535;
        }
        a->span[i].group=group;
        ActorSpan *bounds=a->span+group-1;
        for(unsigned j=p->first;j<p->first+p->indices;j++){
            unsigned id=indices[j];
            if(id>=m->vertices)return NULL;
            if(track)marks[id]=group;
            if(id<bounds->lo)bounds->lo=id;
            if(id>=bounds->hi)bounds->hi=id+1;
        }
    }
    if(track)actor_runs(a,group,marks,next);
    a->offset=d->geometry_offset;a->lod=d->lod;a->vertices=m->vertices;
    a->passes=m->passes;a->indices=m->indices;a->valid=1;
    return a->span;
}
// A texture seam can split a moving point into several vertices with
// different UVs. On this immutable geometry, position, normal, baked
// light and skin inputs determine everything except UV. Record a short
// backward distance only on exact byte equality. Hash collisions or
// larger gaps simply take the normal path. No media pointer is retained.
enum { ALIAS_SIZE=3072, ALIAS_SETS=8, ALIAS_WAYS=4 };
typedef struct ActorAliases {
    unsigned offset,vertices,skinned;
    uint8_t back[ALIAS_SIZE];
} ActorAliases;
static const uint8_t *actor_aliases(const Draw *d){
    const Mesh *m=d->mesh;
    if(!m->vertices||m->vertices>ALIAS_SIZE||d->kind!=MEDIA_ACTOR)return NULL;
    static ActorAliases pool[ALIAS_SETS][ALIAS_WAYS];
    static uint8_t next[ALIAS_SETS];
    unsigned set=(d->geometry_offset*2654435761u)>>29;
    for(unsigned j=0;j<ALIAS_WAYS;j++){
        const ActorAliases *a=&pool[set][j];
        if(a->offset==d->geometry_offset&&a->vertices==m->vertices&&a->skinned==m->skinned)
            return a->back;
    }
    ActorAliases *a=&pool[set][next[set]];
    next[set]=(next[set]+1)%ALIAS_WAYS;
    uint16_t last[1024]={0};
    for(unsigned i=0;i<m->vertices;i++){
        const PackedVertex *v=packed_at(m,i);
        uint32_t xyz[3];
        __builtin_memcpy(xyz,v->p,12);
        unsigned h=(xyz[0]*2246822519u+xyz[1]*3266489917u+xyz[2]*2654435761u)>>22;
        unsigned dist=i+1-last[h];
        a->back[i]=0;
        if(last[h]&&dist<=255u){
            const PackedVertex *p=packed_at(m,i-dist);
            if(!memcmp(p->p,v->p,12)&&!memcmp((const uint8_t*)p+20,
                   (const uint8_t*)v+20,mesh_stride(m)-20))
                a->back[i]=(uint8_t)dist;
        }
        last[h]=(uint16_t)(i+1);
    }
    a->offset=d->geometry_offset;a->vertices=m->vertices;a->skinned=m->skinned;
    return a->back;
}

