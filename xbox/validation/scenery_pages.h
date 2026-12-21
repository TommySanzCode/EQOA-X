#pragma once
#include <stdint.h>
#include <string.h>

// A page starts at a multiple of 128 32-byte vertices.  The stream may
// shrink or gain new holes every frame. A single tag is enough because the
// complete object must start at the same address with an unchanged length.
// Every object is emitted once contiguously and the cursor only advances.
// A wrap in a bank cancels that bank's records before the first overwrite.
typedef struct {
    uint32_t start[2][2][512];
    uint32_t serial;
    unsigned current;
} SceneryPages;

static inline void pages_begin(SceneryPages *p){
    p->current^=1;
    memset(p->start[p->current],0,sizeof p->start[0]);
}
static inline void pages_wrap(SceneryPages *p,unsigned bank){
    for(unsigned i=0;i<2;i++)memset(p->start[i][bank],0,sizeof p->start[0][0]);
}
// Use a new version on every relight, including a new or recycled object.
// On exhaustion, remain on the full-copy path for the rest of this session.
static inline uint32_t pages_new(SceneryPages *p){
    if(p->serial!=UINT32_MAX)++p->serial;
    return p->serial;
}
static inline int pages_match(SceneryPages *p,unsigned bank,unsigned first,uint32_t version){
    // Page zero also holds the HUD quad and may be overwritten after draws.
    if(first<128||(first&127)||first>=65536u||!version||version==UINT32_MAX)return 0;
    unsigned i=first>>7;
    p->start[p->current][bank][i]=version;
    return p->start[p->current^1][bank][i]==version;
}
